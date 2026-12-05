"""Spec 012, PR 1: the hosted gateway, the only way out to a hosted model (AC-1 to AC-9, AC-12).

The hosted model and the local detector are slow and non-deterministic, so they're faked. The
database is the behaviour here (transactions, RLS, grants), so it's the real test database,
reached as `lumen_app` like the app does.
"""

import json
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from lumen.api.event_log import EventLog
from lumen.config import get_settings
from lumen.db.repository import save_context, set_local_only
from lumen.db.session import make_session_factory
from lumen.domain.hosted import Feature
from lumen.privacy.hosted import (
    HostedGateway,
    HostedUnavailableError,
    Reason,
    load_instructions,
)
from lumen.privacy.provider import HostedReply, MalformedReplyError
from lumen.privacy.redaction import Redactor
from tests.conftest import as_role
from tests.db.factories import new_user
from tests.privacy.test_redaction import FakeDetector, reply

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
FEATURE = Feature.REHYDRATION_MEASUREMENT
INSTRUCTIONS = load_instructions("tests.privacy", "reflect_test_v1")

TEXT = "Ana criticised my report at Deloitte again."
SENT = "[PERSON_1] criticised my report at [ORG_1] again."
REPLY = HostedReply("It sounds like [PERSON_1]'s feedback at [ORG_1] stung.", 12, 9)
SHOWN = "It sounds like Ana's feedback at Deloitte stung."


class FakeHostedModel:
    """Records what it's sent. `during_call` runs while it "answers", as a real call would."""

    provider = "fake-provider"
    model = "fake-model-1"

    def __init__(self) -> None:
        self.reply = REPLY
        self.error: Exception | None = None
        self.calls: list[tuple[str, str]] = []
        self.during_call: Callable[[], None] = lambda: None

    def complete(self, instructions: str, content: str) -> HostedReply:
        self.calls.append((instructions, content))
        self.during_call()
        if self.error is not None:
            raise self.error
        return self.reply


@pytest.fixture
def model() -> FakeHostedModel:
    return FakeHostedModel()


@pytest.fixture
def detector() -> FakeDetector:
    return FakeDetector({TEXT: reply(("Ana", "PERSON"), ("Deloitte", "ORG"))})


@pytest.fixture
def app_sessions(clean_db: Engine) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(as_role(get_settings().test_database_url, "lumen_app"))
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def log_lines() -> list[str]:
    return []


@pytest.fixture
def owner(clean_db: Engine) -> uuid.UUID:
    """A person with no settings row, so local-only is on (Q5)."""
    with Session(clean_db) as db, db.begin():
        return new_user(db)


@pytest.fixture
def allowed(clean_db: Engine, owner: uuid.UUID) -> uuid.UUID:
    """The same person, with local-only turned off."""
    with Session(clean_db) as db, db.begin():
        set_local_only(db, owner, False, NOW)
    return owner


MakeGateway = Callable[..., HostedGateway]


@pytest.fixture
def make_gateway(
    app_sessions: sessionmaker[Session],
    model: FakeHostedModel,
    detector: FakeDetector,
    log_lines: list[str],
) -> MakeGateway:
    def make(
        *,
        server_local_only: bool = False,
        configured: bool = True,
        sessions: sessionmaker[Session] | None = None,
    ) -> HostedGateway:
        return HostedGateway(
            sessions=app_sessions if sessions is None else sessions,
            redactor=Redactor(detector),
            model=model if configured else None,
            server_local_only=server_local_only,
            clock=lambda: NOW,
            log=EventLog(lambda: NOW, log_lines.append),
        )

    return make


def ask(gateway: HostedGateway, owner: uuid.UUID, value: str = TEXT) -> str:
    return gateway.ask(owner=owner, feature=FEATURE, instructions=INSTRUCTIONS, text=value)


def refused(gateway: HostedGateway, owner: uuid.UUID, value: str = TEXT) -> HostedUnavailableError:
    with pytest.raises(HostedUnavailableError) as raised:
        ask(gateway, owner, value)
    return raised.value


def rows(engine: Engine) -> list[dict[str, Any]]:
    """Every audit row, read as the owner, without its id."""
    with engine.connect() as conn:
        result = conn.execute(text("SELECT * FROM hosted_calls ORDER BY started_at, id"))
        return [{k: v for k, v in row._asdict().items() if k != "id"} for row in result]


def events(log_lines: list[str]) -> list[dict[str, Any]]:
    parsed = [json.loads(line) for line in log_lines]
    return [
        {k: v for k, v in e.items() if k != "ts"} for e in parsed if e["event"] == "hosted_call"
    ]


def blocked_row(owner: uuid.UUID, outcome: str) -> dict[str, Any]:
    return {
        "user_id": owner,
        "started_at": NOW,
        "feature": FEATURE.value,
        "outcome": outcome,
        "provider": None,
        "model": None,
        "placeholder_counts": {},
        "input_tokens": None,
        "output_tokens": None,
        "duration_ms": None,
        "sent_text": None,
    }


def without_duration(row: dict[str, Any]) -> dict[str, Any]:
    assert isinstance(row["duration_ms"], int) and row["duration_ms"] >= 0
    return {**row, "duration_ms": "measured"}


def test_ac1_only_tier1_text_leaves_and_the_reply_comes_back_rehydrated(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    allowed: uuid.UUID,
    clean_db: Engine,
    log_lines: list[str],
) -> None:
    open_transactions: list[int] = []

    def count_open_transactions() -> None:
        # A call can take up to a minute: holding a transaction would hold a pooled connection.
        with clean_db.connect() as other:
            open_transactions.append(
                other.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE usename = 'lumen_app' AND xact_start IS NOT NULL "
                        "AND datname = current_database()"
                    )
                )
                or 0
            )

    model.during_call = count_open_transactions
    assert ask(make_gateway(), allowed) == SHOWN

    assert open_transactions == [0]
    assert model.calls == [(INSTRUCTIONS.text, SENT)]
    assert [without_duration(r) for r in rows(clean_db)] == [
        {
            "user_id": allowed,
            "started_at": NOW,
            "feature": FEATURE.value,
            "outcome": "sent",
            "provider": "fake-provider",
            "model": "fake-model-1",
            "placeholder_counts": {"PERSON": 1, "ORG": 1},
            "input_tokens": 12,
            "output_tokens": 9,
            "duration_ms": "measured",
            "sent_text": SENT,
        }
    ]
    [logged] = events(log_lines)
    assert logged.keys() == {"event", "feature", "outcome", "duration_ms"}
    assert (logged["feature"], logged["outcome"]) == (FEATURE.value, "sent")


def test_ac2_a_new_person_is_local_only_and_nothing_is_sent(
    make_gateway: MakeGateway, model: FakeHostedModel, owner: uuid.UUID, clean_db: Engine
) -> None:
    assert refused(make_gateway(), owner).reason is Reason.LOCAL_ONLY
    assert model.calls == []
    assert rows(clean_db) == [blocked_row(owner, "local_only")]


def test_ac3_the_servers_switch_overrides_the_person(
    make_gateway: MakeGateway, model: FakeHostedModel, allowed: uuid.UUID, clean_db: Engine
) -> None:
    assert refused(make_gateway(server_local_only=True), allowed).reason is Reason.LOCAL_ONLY
    assert model.calls == []
    assert rows(clean_db) == [blocked_row(allowed, "local_only")]


@pytest.fixture
def unreachable() -> Iterator[tuple[sessionmaker[Session], list[object]]]:
    """Sessions whose database refuses every connection, and a record of each attempt."""
    engine = create_engine("postgresql+psycopg://nobody:nothing@127.0.0.1:1/none")
    attempts: list[object] = []
    event.listen(engine, "do_connect", lambda *args: attempts.append(args))
    yield make_session_factory(engine), attempts
    engine.dispose()


def test_ac3b_the_checks_that_need_no_database_come_first(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    owner: uuid.UUID,
    unreachable: tuple[sessionmaker[Session], list[object]],
) -> None:
    sessions, attempts = unreachable
    # The server forces local-only: the person's settings are never read, so a database that
    # would fail can't turn this into storage_failed. Its row can't be written either (Q12).
    gateway = make_gateway(server_local_only=True, sessions=sessions)
    assert refused(gateway, owner).reason is Reason.LOCAL_ONLY
    assert len(attempts) == 1  # the blocked row's write only, never a read

    # No key, and the person is local-only too: the key is checked first.
    assert refused(make_gateway(configured=False), owner).reason is Reason.NOT_CONFIGURED
    # The server's switch comes before the key.
    gateway = make_gateway(server_local_only=True, configured=False)
    assert refused(gateway, owner).reason is Reason.LOCAL_ONLY
    assert model.calls == []


def test_ac6_failed_redaction_sends_nothing(
    model: FakeHostedModel,
    allowed: uuid.UUID,
    app_sessions: sessionmaker[Session],
    log_lines: list[str],
    clean_db: Engine,
) -> None:
    gateway = HostedGateway(
        sessions=app_sessions,
        redactor=Redactor(FakeDetector(fail_on=TEXT)),
        model=model,
        server_local_only=False,
        clock=lambda: NOW,
        log=EventLog(lambda: NOW, log_lines.append),
    )
    assert refused(gateway, allowed).reason is Reason.REDACTION_UNAVAILABLE
    assert model.calls == []
    assert rows(clean_db) == [blocked_row(allowed, "redaction_unavailable")]


@pytest.mark.parametrize(
    ("break_it", "reason", "tokens"),
    [
        # A provider's error can quote the request.
        (
            lambda m: setattr(m, "error", TimeoutError(f"timed out sending {SENT}")),
            "provider_failed",
            (None, None),
        ),
        (lambda m: setattr(m, "reply", HostedReply("  ", 7, 0)), "bad_reply", (7, 0)),
        (lambda m: setattr(m, "error", MalformedReplyError()), "bad_reply", (None, None)),
    ],
)
def test_ac7_a_failed_call_is_recorded_with_what_was_sent(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    allowed: uuid.UUID,
    clean_db: Engine,
    break_it: Callable[[FakeHostedModel], None],
    reason: str,
    tokens: tuple[int | None, int | None],
) -> None:
    break_it(model)
    error = refused(make_gateway(), allowed)

    assert error.reason is Reason(reason)
    assert (str(error), error.__cause__, error.__context__) == ("", None, None)
    [row] = rows(clean_db)
    assert without_duration(row) == {
        **blocked_row(allowed, reason),
        "provider": "fake-provider",
        "model": "fake-model-1",
        "placeholder_counts": {"PERSON": 1, "ORG": 1},
        "input_tokens": tokens[0],
        "output_tokens": tokens[1],
        "duration_ms": "measured",
        "sent_text": SENT,
    }


@pytest.fixture
def revoked(clean_db: Engine) -> Iterator[Callable[[str], None]]:
    """Takes a privilege away from lumen_app for one test, so a real write or read fails."""
    taken: list[str] = []

    def revoke(grant: str) -> None:
        with clean_db.begin() as conn:
            conn.execute(text(f"REVOKE {grant} FROM lumen_app"))
        taken.append(grant)

    yield revoke
    with clean_db.begin() as conn:
        for grant in taken:
            conn.execute(text(f"GRANT {grant} TO lumen_app"))


@pytest.mark.parametrize("grant", ["INSERT ON hosted_calls", "SELECT ON user_settings"])
def test_ac8_no_audit_no_call(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    allowed: uuid.UUID,
    clean_db: Engine,
    log_lines: list[str],
    revoked: Callable[[str], None],
    grant: str,
) -> None:
    revoke = revoked
    revoke(grant)
    assert refused(make_gateway(), allowed).reason is Reason.STORAGE_FAILED
    assert model.calls == []
    assert rows(clean_db) == []
    assert [e["outcome"] for e in events(log_lines)] == ["storage_failed"]


def test_ac8b_the_record_survives_a_failed_call_and_a_rolled_back_request(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    allowed: uuid.UUID,
    app_sessions: sessionmaker[Session],
    clean_db: Engine,
) -> None:
    seen: list[list[tuple[str, str]]] = []

    def look() -> None:
        # Records only: an assertion here would become provider_failed, which is expected anyway.
        with clean_db.connect() as other:
            found = other.execute(text("SELECT outcome::text, sent_text FROM hosted_calls"))
            seen.append([(outcome, sent) for outcome, sent in found])

    model.during_call = look
    model.error = RuntimeError("the provider failed")

    with app_sessions() as request:
        request.begin()
        request.execute(text("SELECT 1"))  # the request's own work, in its open transaction
        assert refused(make_gateway(), allowed).reason is Reason.PROVIDER_FAILED
        request.rollback()  # as a failed request would

    assert seen == [[("sending", SENT)]]
    [row] = rows(clean_db)
    assert (row["outcome"], row["sent_text"]) == ("provider_failed", SENT)
    assert isinstance(row["duration_ms"], int)


@pytest.mark.parametrize("case", ["local_only", "redaction_unavailable"])
def test_ac8c_a_blocked_attempt_keeps_its_reason_when_its_row_cant_be_written(
    model: FakeHostedModel,
    owner: uuid.UUID,
    app_sessions: sessionmaker[Session],
    clean_db: Engine,
    log_lines: list[str],
    revoked: Callable[[str], None],
    case: str,
) -> None:
    if case == "redaction_unavailable":
        with Session(clean_db) as db, db.begin():
            set_local_only(db, owner, False, NOW)
    revoked("INSERT ON hosted_calls")
    gateway = HostedGateway(
        sessions=app_sessions,
        redactor=Redactor(FakeDetector(fail_on=TEXT)),
        model=model,
        server_local_only=False,
        clock=lambda: NOW,
        log=EventLog(lambda: NOW, log_lines.append),
    )

    assert refused(gateway, owner).reason is Reason(case)
    assert model.calls == []
    assert rows(clean_db) == []
    assert [e["outcome"] for e in events(log_lines)] == [case]


def test_ac9_names_in_the_personal_context_are_replaced_and_the_context_never_sent(
    model: FakeHostedModel,
    allowed: uuid.UUID,
    app_sessions: sessionmaker[Session],
    clean_db: Engine,
    log_lines: list[str],
) -> None:
    context = "Rosa visits on Thursdays."
    with Session(clean_db) as db, db.begin():
        save_context(db, allowed, context, NOW)
    # The detector finds Rosa in the context, and misses her in the text.
    detector = FakeDetector({context: reply(("Rosa", "PERSON"))})
    gateway = HostedGateway(
        sessions=app_sessions,
        redactor=Redactor(detector),
        model=model,
        server_local_only=False,
        clock=lambda: NOW,
        log=EventLog(lambda: NOW, log_lines.append),
    )

    ask(gateway, allowed, "Rosa called.")

    assert model.calls == [(INSTRUCTIONS.text, "[PERSON_1] called.")]
    received = " ".join(model.calls[0])
    assert [word for word in ("Rosa", "visits", "Thursdays") if word in received] == []


def everything_stored(engine: Engine) -> str:
    """Every row of every table as text, except the audit rows' `sent_text`."""
    with engine.connect() as conn:
        tables = conn.scalars(
            text(
                "SELECT quote_ident(table_schema) || '.' || quote_ident(table_name) "
                "FROM information_schema.tables "
                "WHERE table_schema IN ('public', 'auth') AND table_type = 'BASE TABLE'"
            )
        ).all()
        return " ".join(
            # Table names from information_schema, quoted by quote_ident.
            str(conn.scalars(text(f"SELECT (to_jsonb(t) - 'sent_text')::text FROM {t} t")).all())  # noqa: S608
            for t in tables
        )


def test_ac12_identifiers_go_nowhere_and_tier1_words_only_to_the_audit_and_the_model(
    make_gateway: MakeGateway,
    model: FakeHostedModel,
    detector: FakeDetector,
    allowed: uuid.UUID,
    clean_db: Engine,
    log_lines: list[str],
) -> None:
    identifier, ordinary = "Zyrkowski", "quokkaflux"
    value = f"{identifier} said {ordinary} again."
    detector.replies[value] = reply((identifier, "PERSON"))
    model.reply = HostedReply("Noted: [PERSON_1].", 5, 3)

    assert ask(make_gateway(), allowed, value) == f"Noted: {identifier}."
    model.error = RuntimeError(value)  # a provider error that quotes the request
    error = refused(make_gateway(), allowed, value)

    sent = " ".join(content for _, content in model.calls)
    audit = [r["sent_text"] for r in rows(clean_db)]
    stored, logged, raised = (
        everything_stored(clean_db),
        "\n".join(log_lines),
        f"{error!s} {error!r}",
    )
    assert identifier not in sent + str(audit) + stored + logged + raised
    assert ordinary in sent and audit == [f"[PERSON_1] said {ordinary} again."] * 2
    assert ordinary not in stored + logged + raised
    assert {frozenset(e) for e in events(log_lines)} == {
        frozenset({"event", "feature", "outcome", "duration_ms"})
    }
