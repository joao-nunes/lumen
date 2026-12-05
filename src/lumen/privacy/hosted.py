"""The hosted gateway (spec 012): the only way out of the machine to a hosted model.

A feature hands the gateway the person's Tier 0 text. The gateway checks local-only mode,
redacts the text itself, records exactly what will leave in the audit log and commits that
record, sends only the Tier 1 text, and re-hydrates the reply. Every failure fails closed with
a `HostedUnavailableError` that carries a reason and nothing else.
"""

import re
import time
import uuid
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from importlib.resources import files
from typing import NoReturn, Protocol

from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from lumen.db.repository import (
    finish_hosted_call,
    get_context,
    get_local_only,
    record_hosted_call,
)
from lumen.db.scope import user_transaction
from lumen.domain.hosted import Feature, Outcome
from lumen.privacy.openai import OpenAIModel
from lumen.privacy.provider import HostedModel, HostedReply, MalformedReplyError
from lumen.privacy.redaction import (
    Pseudonymized,
    RedactionUnavailableError,
    Redactor,
    rehydrate,
)

_PROMPT_NAME = re.compile(r"[a-z][a-z0-9_]*_v[0-9]+")


class Reason(StrEnum):
    """Why a hosted call didn't happen, or didn't succeed (spec 012 §2.1)."""

    LOCAL_ONLY = "local_only"
    NOT_CONFIGURED = "not_configured"
    REDACTION_UNAVAILABLE = "redaction_unavailable"
    STORAGE_FAILED = "storage_failed"
    PROVIDER_FAILED = "provider_failed"
    BAD_REPLY = "bad_reply"


class HostedUnavailableError(Exception):
    """No reply from a hosted model, and why.

    It carries no message and is always raised with no cause or context: a provider's
    exception, or a database's, can quote the request.
    """

    def __init__(self, reason: Reason) -> None:
        super().__init__()
        self.reason = reason

    def __repr__(self) -> str:
        return f"HostedUnavailableError({self.reason.value})"


# The models whose placeholder replies were measured (spec 012 §2.5, evals/rehydration/). A
# model that writes placeholders differently could break re-hydration, so no other is used.
MEASURED_MODELS = frozenset({"gpt-6-luna"})


def hosted_model(
    model: str, api_key: SecretStr | None, *, for_measurement: bool = False
) -> HostedModel | None:
    """The provider's client from the settings, or None when no key is set or the model wasn't
    measured: either way the gateway blocks the call as `not_configured` (Q18).

    This is how the rest of Lumen gets one: only this module imports the client (§2.2). Only
    the measurement script passes `for_measurement`, to measure a model before it's listed (Q17).
    """
    if api_key is None or not api_key.get_secret_value():
        return None
    if model not in MEASURED_MODELS and not for_measurement:
        return None
    return OpenAIModel(model=model, api_key=api_key)


class CallLog(Protocol):
    """Where the gateway reports each call's outcome: `EventLog`, which allowlists the fields."""

    def hosted_call(self, *, feature: Feature, outcome: Outcome, duration_ms: int) -> None: ...


_LOADER = object()


class Instructions:
    """Lumen's own instructions for a hosted model, never the person's text.

    Only `load_instructions` builds one, from a versioned file in a `prompts/` folder.
    """

    __slots__ = ("name", "text")

    def __init__(self, name: str, text: str, *, key: object) -> None:
        if key is not _LOADER:
            raise TypeError("Instructions come only from load_instructions")
        self.name, self.text = name, text

    def __repr__(self) -> str:
        return f"Instructions({self.name})"


def load_instructions(package: str, name: str) -> Instructions:
    """The prompt `prompts/<name>.txt` in `package`, such as `reflection_v1`."""
    if not _PROMPT_NAME.fullmatch(name):
        raise ValueError(f"Not a versioned prompt name: {name!r}")
    text = (files(package) / "prompts" / f"{name}.txt").read_text(encoding="utf-8")
    return Instructions(name, text, key=_LOADER)


def _placeholder_counts(pseudonymized: Pseudonymized) -> dict[str, int]:
    # Placeholders look like "[PERSON_1]": the type is what's before the last underscore.
    return dict(Counter(p[1:].rsplit("_", 1)[0] for p in pseudonymized.mapping))


class HostedGateway:
    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        redactor: Redactor,
        model: HostedModel | None,
        server_local_only: bool,
        clock: Callable[[], datetime],
        log: CallLog,
    ) -> None:
        """`model` is None when no API key is set. `sessions` act as `lumen_app`, under RLS."""
        self._sessions, self._redactor, self._model = sessions, redactor, model
        self._server_local_only = server_local_only
        self._clock, self._log = clock, log

    def ask(
        self, *, owner: uuid.UUID, feature: Feature, instructions: Instructions, text: str
    ) -> str:
        """The hosted model's reply to the person's `text`, re-hydrated, or an error.

        Every raise below happens outside an `except` block, so no error chains another.
        """
        call = _Call(owner, feature, self._clock(), time.perf_counter())

        # Step 1, in order (§2.1): the checks that need no database come first.
        if self._server_local_only:
            self._blocked(call, Reason.LOCAL_ONLY)
        model = self._model
        if model is None:
            self._blocked(call, Reason.NOT_CONFIGURED)
        settings = self._read_settings(owner)
        if settings is None:
            self._fail(call, Reason.STORAGE_FAILED)
        local_only, context = settings
        if local_only:
            self._blocked(call, Reason.LOCAL_ONLY)

        # Step 2: redaction, with the personal context used for known names only.
        pseudonymized = self._redact(text, owner, context)
        if pseudonymized is None:
            self._blocked(call, Reason.REDACTION_UNAVAILABLE)

        # Step 3: no audit, no call. The row is committed before anything is sent.
        call_id = uuid.uuid4()
        if not self._record_sending(call, call_id, model, pseudonymized):
            self._fail(call, Reason.STORAGE_FAILED)

        # Step 4: send.
        reply = self._send(model, instructions, pseudonymized.text)
        if isinstance(reply, Reason):
            self._finish(call, call_id, Outcome(reply.value), None)
            self._fail(call, reply)
        if not reply.text.strip():
            self._finish(call, call_id, Outcome.BAD_REPLY, reply)
            self._fail(call, Reason.BAD_REPLY)

        # Steps 5 and 6: re-hydrate, then record the ending in a new transaction.
        answer = rehydrate(reply.text, pseudonymized)
        self._finish(call, call_id, Outcome.SENT, reply)
        self._log.hosted_call(feature=feature, outcome=Outcome.SENT, duration_ms=call.elapsed())
        return answer

    def _read_settings(self, owner: uuid.UUID) -> tuple[bool, str] | None:
        """The person's local-only setting and, only if it's off, their personal context."""
        try:
            with user_transaction(self._sessions, owner) as db:
                if get_local_only(db, owner):
                    return True, ""
                return False, get_context(db, owner)
        except Exception:  # any failure to read fails closed as storage_failed
            return None

    def _redact(self, text: str, owner: uuid.UUID, context: str) -> Pseudonymized | None:
        try:
            return self._redactor.pseudonymize(text, owner=owner, context=context)
        except RedactionUnavailableError:
            return None

    def _record_sending(
        self, call: "_Call", call_id: uuid.UUID, model: HostedModel, sent: Pseudonymized
    ) -> bool:
        try:
            with user_transaction(self._sessions, call.owner) as db:
                record_hosted_call(
                    db,
                    call_id=call_id,
                    user_id=call.owner,
                    started_at=call.started_at,
                    feature=call.feature,
                    outcome=Outcome.SENDING,
                    provider=model.provider,
                    model=model.model,
                    placeholder_counts=_placeholder_counts(sent),
                    sent_text=sent.text,
                )
        except Exception:  # no audit, no call
            return False
        return True

    @staticmethod
    def _send(model: HostedModel, instructions: Instructions, content: str) -> HostedReply | Reason:
        """The reply, or why there's none: never retried, never another provider."""
        try:
            return model.complete(instructions.text, content)
        except MalformedReplyError:
            return Reason.BAD_REPLY
        except Exception:
            return Reason.PROVIDER_FAILED

    def _finish(
        self, call: "_Call", call_id: uuid.UUID, outcome: Outcome, reply: HostedReply | None
    ) -> None:
        # If this fails, the row stays `sending`, which is honest: what left is recorded.
        with suppress(Exception), user_transaction(self._sessions, call.owner) as db:
            finish_hosted_call(
                db,
                call_id,
                outcome=outcome,
                input_tokens=reply.input_tokens if reply else None,
                output_tokens=reply.output_tokens if reply else None,
                duration_ms=call.elapsed(),
            )

    def _blocked(self, call: "_Call", reason: Reason) -> NoReturn:
        """A final row for an attempt that sent nothing. If it can't be written, the original
        reason still stands (Q12): it's why no call happened."""
        with suppress(Exception), user_transaction(self._sessions, call.owner) as db:
            record_hosted_call(
                db,
                call_id=uuid.uuid4(),
                user_id=call.owner,
                started_at=call.started_at,
                feature=call.feature,
                outcome=Outcome(reason.value),
            )
        self._fail(call, reason)

    def _fail(self, call: "_Call", reason: Reason) -> NoReturn:
        self._log.hosted_call(
            feature=call.feature, outcome=Outcome(reason.value), duration_ms=call.elapsed()
        )
        raise HostedUnavailableError(reason)


@dataclass(frozen=True, slots=True)
class _Call:
    owner: uuid.UUID
    feature: Feature
    started_at: datetime
    timer: float

    def elapsed(self) -> int:
        return int((time.perf_counter() - self.timer) * 1000)
