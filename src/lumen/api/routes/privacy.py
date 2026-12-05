"""Local-only mode and the hosted-call audit log (spec 012 §2.3, §2.4)."""

import base64
import binascii
import uuid
from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, StrictBool

from lumen.api.dependencies import ContainerDep, CurrentUser, UserDb
from lumen.api.errors import ApiError, error_responses
from lumen.db.repository import get_local_only, hosted_calls_page, set_local_only
from lumen.domain.hosted import Feature, Outcome

router = APIRouter(prefix="/api")

PAGE_SIZE = 50


class PrivacyIn(BaseModel):
    local_only: StrictBool


class PrivacyOut(BaseModel):
    local_only: bool
    # LOCAL_ONLY_MODE: the server keeps everyone local, whatever their own setting says.
    server_local_only: bool


class HostedCallOut(BaseModel):
    id: uuid.UUID
    started_at: datetime
    feature: Feature
    outcome: Outcome
    model: str | None
    # The Tier 1 text exactly as sent; None for an attempt that was blocked.
    sent_text: str | None


class HostedCallsPage(BaseModel):
    calls: list[HostedCallOut]
    # Opaque: pass it back as `cursor` for the next, older page. None on the last page.
    next: str | None


@router.get("/settings/privacy", responses=error_responses(401))
def read_privacy(user: CurrentUser, db: UserDb, container: ContainerDep) -> PrivacyOut:
    return PrivacyOut(
        local_only=get_local_only(db, user.user_id),
        server_local_only=container.server_local_only,
    )


@router.put("/settings/privacy", responses=error_responses(401, 403, 415, 422))
def write_privacy(
    body: PrivacyIn, user: CurrentUser, db: UserDb, container: ContainerDep
) -> PrivacyOut:
    """Saves the person's choice, even when the server forces local-only."""
    set_local_only(db, user.user_id, body.local_only, container.clock())
    return PrivacyOut(local_only=body.local_only, server_local_only=container.server_local_only)


def _encode(started_at: datetime, call_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{started_at.isoformat()}|{call_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        started, call_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        when = datetime.fromisoformat(started)
        if when.tzinfo is None:
            raise ValueError("A cursor's time is always in UTC")
        return when, uuid.UUID(call_id)
    except (ValueError, binascii.Error, UnicodeError):
        raise ApiError(422, "invalid_cursor", "This page link is invalid.") from None


@router.get("/hosted-calls", responses=error_responses(401, 422))
def list_hosted_calls(user: CurrentUser, db: UserDb, cursor: str | None = None) -> HostedCallsPage:
    """The person's audit log, newest first, a page at a time."""
    before = None if cursor is None else _decode(cursor)
    rows = hosted_calls_page(db, user.user_id, before=before, limit=PAGE_SIZE + 1)
    page = rows[:PAGE_SIZE]
    return HostedCallsPage(
        calls=[
            HostedCallOut(
                id=row.id,
                started_at=row.started_at,
                feature=Feature(row.feature),
                outcome=Outcome(row.outcome),
                model=row.model,
                sent_text=row.sent_text,
            )
            for row in page
        ],
        next=_encode(page[-1].started_at, page[-1].id) if len(rows) > PAGE_SIZE else None,
    )
