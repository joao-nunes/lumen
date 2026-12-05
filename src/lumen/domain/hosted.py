"""What the hosted-call audit log records (spec 012 §2.4)."""

from enum import StrEnum


class Feature(StrEnum):
    """Who asked for a hosted call. A feature that calls the gateway adds itself here."""

    # Spec 012 PR 2: the re-hydration measurement, on synthetic text, through the real path.
    REHYDRATION_MEASUREMENT = "rehydration_measurement"


class Outcome(StrEnum):
    """How a hosted call ended, as logged. The audit table holds every value but
    `STORAGE_FAILED`, which by definition couldn't be written there."""

    SENDING = "sending"
    SENT = "sent"
    LOCAL_ONLY = "local_only"
    NOT_CONFIGURED = "not_configured"
    REDACTION_UNAVAILABLE = "redaction_unavailable"
    STORAGE_FAILED = "storage_failed"
    PROVIDER_FAILED = "provider_failed"
    BAD_REPLY = "bad_reply"
