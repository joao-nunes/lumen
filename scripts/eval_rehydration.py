"""Measures how the hosted model writes placeholders back (spec 012 §2.5).

make eval-rehydration    # the redaction set's dev entries, through the gateway's real path

The entries are synthetic and public, so nothing real leaves the machine. Each is redacted by
the local model and sent through `HostedGateway` with a test user whose local-only mode is off,
an empty personal context, and audit rows in the test database, so the run also checks the
path end to end. The test user and its rows are deleted afterwards.

Spending is capped in code: the run refuses to start unless even the worst case, every reply
using its whole token cap, costs less than BUDGET_USD, and stops if what it has spent reaches
it. Every run's output, entry by entry, is saved in evals/rehydration/runs/ (not committed).
"""

import hashlib
import json
import sys
import time
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, delete, func, make_url, select
from sqlalchemy.orm import Session, sessionmaker

from lumen.config import get_settings
from lumen.db.models import HostedCall, User
from lumen.db.repository import create_user, set_local_only
from lumen.domain.hosted import Feature, Outcome
from lumen.privacy.evaluation import load_entries
from lumen.privacy.hosted import (
    HostedGateway,
    HostedUnavailableError,
    hosted_model,
    load_instructions,
)
from lumen.privacy.ollama import OllamaDetector
from lumen.privacy.placeholder_forms import PlaceholderForms, count_forms
from lumen.privacy.provider import MAX_REPLY_TOKENS, HostedModel, HostedReply
from lumen.privacy.redaction import Redactor

ROOT = Path(__file__).parents[1]
ENTRIES = ROOT / "evals" / "redaction" / "entries.jsonl"
RUNS = ROOT / "evals" / "rehydration" / "runs"
MEASURED = ROOT / "evals" / "rehydration" / "measured_model.json"
PROMPTS = ROOT / "src" / "lumen" / "privacy" / "prompts"
PROMPT = "rehydration_v1"
SPLIT = "dev"

# The owner put $20 on the account; this run may use at most a small part of it.
BUDGET_USD = 1.00
# gpt-6-luna's listed price per million tokens is $0.10 in and $0.50 out (checked 2026-12-05);
# the guard assumes ten times that, in case the listing is wrong.
USD_PER_INPUT_TOKEN = 10 * 0.10 / 1_000_000
USD_PER_OUTPUT_TOKEN = 10 * 0.50 / 1_000_000
# Generous: about 3 characters per token for these languages, plus the message overhead.
INPUT_TOKENS_PER_CHAR, INPUT_TOKENS_OVERHEAD = 1 / 3, 50


class Recording:
    """The real client, keeping each exchange's Tier 1 text and raw reply, before re-hydration."""

    def __init__(self, model: HostedModel) -> None:
        self._model = model
        self.provider, self.model = model.provider, model.model
        self.last: tuple[str, HostedReply] | None = None
        self.input_tokens = self.output_tokens = 0

    def complete(self, instructions: str, content: str) -> HostedReply:
        self.last = None
        reply = self._model.complete(instructions, content)
        self.last = (content, reply)
        self.input_tokens += reply.input_tokens
        self.output_tokens += reply.output_tokens
        return reply

    def spent(self) -> float:
        return self.input_tokens * USD_PER_INPUT_TOKEN + self.output_tokens * USD_PER_OUTPUT_TOKEN


class Outcomes:
    """The gateway's CallLog: each call's outcome, as `EventLog` would get it."""

    def __init__(self) -> None:
        self.seen: list[Outcome] = []

    def hosted_call(self, *, feature: Feature, outcome: Outcome, duration_ms: int) -> None:
        self.seen.append(outcome)


def worst_case_usd(instructions: str, texts: list[str], max_reply_tokens: int) -> float:
    inputs = sum(
        (len(instructions) + 2 * len(t)) * INPUT_TOKENS_PER_CHAR + INPUT_TOKENS_OVERHEAD
        for t in texts
    )
    return inputs * USD_PER_INPUT_TOKEN + len(texts) * max_reply_tokens * USD_PER_OUTPUT_TOKEN


def main() -> None:
    settings = get_settings()
    client = hosted_model(settings.hosted_model, settings.hosted_api_key, for_measurement=True)
    if client is None:
        sys.exit("HOSTED_API_KEY isn't set in .env, so nothing can be sent.")
    if settings.local_only_mode:
        sys.exit("LOCAL_ONLY_MODE is true in .env, so the gateway would send nothing.")
    if not settings.ollama_model:
        sys.exit("OLLAMA_MODEL isn't set in .env: the gateway redacts with the local model.")

    entries = [e for e in load_entries(ENTRIES) if e.split == SPLIT]
    instructions = load_instructions("lumen.privacy", PROMPT)
    worst = worst_case_usd(instructions.text, [e.text for e in entries], MAX_REPLY_TOKENS)
    print(f"{len(entries)} entries, worst case ${worst:.2f} (budget ${BUDGET_USD:.2f})")
    if worst >= BUDGET_USD:
        sys.exit("Refusing to start: the worst case could exceed the budget.")

    # The test database, as lumen_app (RLS), with the owner role only to create and delete the
    # test user.
    test_db = make_url(settings.test_database_url).database
    admin = create_engine(settings.test_database_url)
    app = create_engine(make_url(settings.database_url).set(database=test_db))
    with Session(admin) as db, db.begin():
        owner = create_user(db, f"rehydration-{uuid.uuid4().hex}@example.invalid")
        set_local_only(db, owner, False, datetime.now(UTC))

    recording, outcomes = Recording(client), Outcomes()
    gateway = HostedGateway(
        sessions=sessionmaker(app),
        redactor=Redactor(OllamaDetector(settings.ollama_url, settings.ollama_model)),
        model=recording,
        server_local_only=False,
        clock=lambda: datetime.now(UTC),
        log=outcomes,
    )

    rows: list[dict[str, object]] = []
    try:
        for entry in entries:
            if recording.spent() >= BUDGET_USD:
                print("Stopped: the budget is spent.")
                break
            started = time.perf_counter()
            answer, failure = None, None
            try:
                answer = gateway.ask(
                    owner=owner,
                    feature=Feature.REHYDRATION_MEASUREMENT,
                    instructions=instructions,
                    text=entry.text,
                )
            except HostedUnavailableError as error:
                failure = error.reason.value
            sent, reply = recording.last if recording.last else (None, None)
            forms = count_forms(sent, reply.text) if sent and reply else None
            rows.append(
                {
                    "id": entry.id,
                    "language": entry.language,
                    "seconds": round(time.perf_counter() - started, 3),
                    "failure": failure,
                    "sent": sent,
                    "reply": None if reply is None else reply.text,
                    "answer": answer,
                    "input_tokens": None if reply is None else reply.input_tokens,
                    "output_tokens": None if reply is None else reply.output_tokens,
                    "forms": None if forms is None else asdict(forms),
                }
            )
            print(f"{entry.id}: {failure or 'sent'}", flush=True)
            if failure == "provider_failed" and len(rows) == 1:
                print("Stopped: the first call failed at the provider, so the rest would too.")
                break
        with Session(admin) as db:
            audit = dict(
                db.execute(
                    select(HostedCall.outcome, func.count())
                    .where(HostedCall.user_id == owner)
                    .group_by(HostedCall.outcome)
                ).all()
            )
    finally:
        with Session(admin) as db, db.begin():
            db.execute(delete(User).where(User.id == owner))

    saved = save(rows, client.model)
    report(rows, recording, outcomes, audit)
    if len(rows) == len(entries) and all(r["failure"] is None for r in rows):
        record(client.model, saved)
        print(f"Recorded in {MEASURED.relative_to(ROOT)}")
    else:
        print("Not recorded: not every entry got a reply.")
    print(f"\nEach entry's output is in {saved.relative_to(ROOT)}")


def record(model: str, saved: Path) -> None:
    """Which model and prompt were measured, so a change fails a test until measured again."""
    sha256 = hashlib.sha256((PROMPTS / f"{PROMPT}.txt").read_bytes()).hexdigest()
    entry = {"model": model, "prompt": PROMPT, "sha256": sha256, "split": SPLIT, "run": saved.name}
    MEASURED.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")


def save(rows: list[dict[str, object]], model: str) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RUNS / f"{stamp}-{SPLIT}-{model}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps({"prompt": PROMPT, **row}, ensure_ascii=False) + "\n")
    return path


def report(
    rows: list[dict[str, object]],
    recording: Recording,
    outcomes: Outcomes,
    audit: dict[Outcome, int],
) -> None:
    forms = [PlaceholderForms(**f) for r in rows if isinstance(f := r["forms"], dict)]
    with_variant = sum(1 for f in forms if f.variants)
    print(f"\nreplies {len(forms)} of {len(rows)}; failures {Counter(r['failure'] for r in rows)}")
    print(f"logged outcomes {Counter(outcomes.seen)}; audit rows {audit}")
    print(f"placeholders issued {sum(f.issued for f in forms)}")
    print(f"  written exactly  {sum(f.exact for f in forms)}")
    print(f"  variants         {sum(len(f.variants) for f in forms)} in {with_variant} replies")
    print(f"  invented         {sum(len(f.invented) for f in forms)}")
    print(f"  dropped          {sum(len(f.dropped) for f in forms)}")
    print(f"  other brackets   {sum(len(f.other_brackets) for f in forms)}")
    print(f"variant forms   {Counter(v for f in forms for v in f.variants)}")
    print(f"invented        {Counter(v for f in forms for v in f.invented)}")
    print(f"other brackets  {Counter(v for f in forms for v in f.other_brackets)}")
    print(
        f"tokens in {recording.input_tokens}, out {recording.output_tokens}; "
        f"at the listed price ${recording.spent() / 10:.4f}"
    )


if __name__ == "__main__":
    main()
