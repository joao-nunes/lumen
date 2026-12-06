"""Persistence for check-ins.

Repository functions take an explicit `user_id` and never return another
user's rows. Row-Level Security enforces the same rule in the database; the
application-level filter stays as defence in depth.
"""

import uuid
from collections.abc import Iterable, Mapping
from datetime import date, datetime

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from lumen.db import models
from lumen.domain.checkin import Checkin
from lumen.domain.hosted import Feature, Outcome
from lumen.domain.observation import Observation
from lumen.domain.safety_plan import SECTIONS, SavedPlan


def create_user(session: Session, email: str) -> uuid.UUID:
    user = models.User(email=email)
    session.add(user)
    session.flush()
    return user.id


def _get_or_create_tags(
    session: Session, user_id: uuid.UUID, names: Iterable[str]
) -> list[models.Tag]:
    names = sorted(set(names))
    if not names:
        return []
    # ON CONFLICT DO NOTHING makes concurrent creation of the same tag safe.
    session.execute(
        insert(models.Tag)
        .values([{"id": uuid.uuid4(), "user_id": user_id, "name": n} for n in names])
        .on_conflict_do_nothing(index_elements=["user_id", "name"])
    )
    return list(
        session.scalars(
            select(models.Tag).where(models.Tag.user_id == user_id, models.Tag.name.in_(names))
        )
    )


def save_checkin(session: Session, user_id: uuid.UUID, checkin: Checkin) -> uuid.UUID:
    """Save the check-in for its local day, replacing any the day already has.

    Scores and tags are replaced, not merged. The upsert is race-safe: two
    concurrent saves for the same day serialize on the row instead of one
    failing on the unique constraint.
    """
    stmt = insert(models.Checkin).values(
        id=uuid.uuid4(),
        user_id=user_id,
        recorded_at=checkin.recorded_at,
        local_date=checkin.local_date,
        mode=checkin.mode,
    )
    checkin_id = session.scalars(
        stmt.on_conflict_do_update(
            index_elements=["user_id", "local_date"],
            set_={"recorded_at": stmt.excluded.recorded_at, "mode": stmt.excluded.mode},
        ).returning(models.Checkin.id)
    ).one()
    for child in (models.CheckinScore, models.CheckinTag):
        session.execute(delete(child).where(child.checkin_id == checkin_id))
    session.execute(
        insert(models.CheckinScore).values(
            [
                {
                    "checkin_id": checkin_id,
                    "user_id": user_id,
                    "dimension": d,
                    "value": v,
                    "volunteered": d in checkin.volunteered,
                }
                for d, v in checkin.scores.items()
            ]
        )
    )
    tags = _get_or_create_tags(session, user_id, checkin.tags)
    if tags:
        session.execute(
            insert(models.CheckinTag).values(
                [{"checkin_id": checkin_id, "user_id": user_id, "tag_id": t.id} for t in tags]
            )
        )
    return checkin_id


def get_checkin(session: Session, user_id: uuid.UUID, local_date: date) -> Checkin | None:
    row = session.scalars(
        select(models.Checkin)
        .where(models.Checkin.user_id == user_id, models.Checkin.local_date == local_date)
        .options(
            selectinload(models.Checkin.scores),
            selectinload(models.Checkin.tags).selectinload(models.CheckinTag.tag),
        )
    ).one_or_none()
    if row is None:
        return None
    return Checkin(
        recorded_at=row.recorded_at,
        local_date=row.local_date,
        scores={s.dimension: s.value for s in row.scores},
        tags=frozenset(t.tag.name for t in row.tags),
        mode=row.mode,
        volunteered=frozenset(s.dimension for s in row.scores if s.volunteered),
    )


def tag_usage(session: Session, user_id: uuid.UUID) -> list[tuple[str, int]]:
    """The user's tags with the number of check-ins using each, most used first.

    Tags no check-in uses any more (after edits) are left out.
    """
    uses = func.count(models.CheckinTag.checkin_id)
    rows = session.execute(
        select(models.Tag.name, uses)
        .join(models.CheckinTag, models.CheckinTag.tag_id == models.Tag.id)
        .where(models.Tag.user_id == user_id)
        .group_by(models.Tag.name)
        .order_by(uses.desc(), models.Tag.name)
    )
    return [(name, count) for name, count in rows]


def list_observations(
    session: Session, user_id: uuid.UUID, start: date, end: date
) -> list[Observation]:
    """The asked scores for a user between `start` and `end` (inclusive), by local date.

    Only these feed statistics. Volunteered scores lean towards days that stood out, so statistics
    on them would be biased (spec 008 §2.4).
    """
    return _scores(session, user_id, start, end, volunteered=False)


def list_volunteered(
    session: Session, user_id: uuid.UUID, start: date, end: date
) -> list[Observation]:
    """The volunteered scores between `start` and `end`, by local date: for showing, never for
    computing with (spec 009)."""
    return _scores(session, user_id, start, end, volunteered=True)


def _scores(
    session: Session, user_id: uuid.UUID, start: date, end: date, *, volunteered: bool
) -> list[Observation]:
    rows = session.execute(
        select(models.Checkin.local_date, models.CheckinScore.dimension, models.CheckinScore.value)
        .join(models.CheckinScore.checkin)
        .where(
            models.Checkin.user_id == user_id,
            models.Checkin.local_date.between(start, end),
            models.CheckinScore.volunteered.is_(volunteered),
        )
        .order_by(models.Checkin.local_date, models.Checkin.recorded_at)
    )
    return [Observation(day=d, dimension=dim, value=v) for d, dim, v in rows]


def get_context(session: Session, user_id: uuid.UUID) -> str:
    """The person's personal context (spec 010), or "" if they have none."""
    found = session.scalar(
        select(models.PersonalContext.text).where(models.PersonalContext.user_id == user_id)
    )
    return found or ""


def save_context(session: Session, user_id: uuid.UUID, value: str, now: datetime) -> None:
    """Replaces the person's personal context. Empty text deletes it."""
    if not value:
        session.execute(
            delete(models.PersonalContext).where(models.PersonalContext.user_id == user_id)
        )
        return
    stmt = insert(models.PersonalContext).values(user_id=user_id, text=value, updated_at=now)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id"],
            set_={"text": stmt.excluded.text, "updated_at": stmt.excluded.updated_at},
        )
    )


def get_safety_plan(session: Session, user_id: uuid.UUID) -> SavedPlan | None:
    """The person's safety plan (spec 013), or None if they have none."""
    found = session.get(models.SafetyPlan, user_id)
    if found is None:
        return None
    return SavedPlan({key: list(found.sections[key]) for key in SECTIONS}, found.updated_at)


def save_safety_plan(
    session: Session, user_id: uuid.UUID, sections: Mapping[str, list[str]], now: datetime
) -> None:
    """Replaces the person's plan; a missing section is empty. An empty plan deletes it (Q16)."""
    full = {key: list(sections.get(key, [])) for key in SECTIONS}
    if not any(full.values()):
        delete_safety_plan(session, user_id)
        return
    stmt = insert(models.SafetyPlan).values(user_id=user_id, sections=full, updated_at=now)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id"],
            set_={"sections": stmt.excluded.sections, "updated_at": stmt.excluded.updated_at},
        )
    )


def delete_safety_plan(session: Session, user_id: uuid.UUID) -> None:
    session.execute(delete(models.SafetyPlan).where(models.SafetyPlan.user_id == user_id))


def get_local_only(session: Session, user_id: uuid.UUID) -> bool:
    """Whether the person keeps everything on this machine (spec 012). No row means yes (Q5)."""
    found = session.scalar(
        select(models.UserSettings.local_only).where(models.UserSettings.user_id == user_id)
    )
    return True if found is None else found


def set_local_only(session: Session, user_id: uuid.UUID, value: bool, now: datetime) -> None:
    stmt = insert(models.UserSettings).values(user_id=user_id, local_only=value, updated_at=now)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id"],
            set_={"local_only": stmt.excluded.local_only, "updated_at": stmt.excluded.updated_at},
        )
    )


def record_hosted_call(
    session: Session,
    *,
    call_id: uuid.UUID,
    user_id: uuid.UUID,
    started_at: datetime,
    feature: Feature,
    outcome: Outcome,
    provider: str | None = None,
    model: str | None = None,
    placeholder_counts: Mapping[str, int] | None = None,
    sent_text: str | None = None,
) -> None:
    """Writes an audit row (spec 012 §2.4): a blocked attempt, or a call about to be sent."""
    # No RETURNING: the app needs nothing back, and the row is the record, not a cache.
    session.execute(
        insert(models.HostedCall).values(
            id=call_id,
            user_id=user_id,
            started_at=started_at,
            feature=feature.value,
            outcome=outcome.value,
            provider=provider,
            model=model,
            placeholder_counts=dict(placeholder_counts or {}),
            sent_text=sent_text,
        )
    )


def finish_hosted_call(
    session: Session,
    call_id: uuid.UUID,
    *,
    outcome: Outcome,
    input_tokens: int | None,
    output_tokens: int | None,
    duration_ms: int,
) -> None:
    """Records how a sent call ended: the only change the app may make to an audit row."""
    session.execute(
        update(models.HostedCall)
        .where(models.HostedCall.id == call_id)
        .values(
            outcome=outcome.value,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            duration_ms=duration_ms,
        )
    )


def hosted_calls_page(
    session: Session,
    user_id: uuid.UUID,
    *,
    before: tuple[datetime, uuid.UUID] | None,
    limit: int,
) -> list[models.HostedCall]:
    """The person's audit rows, newest first, strictly before `before` in (started_at, id)."""
    order = (models.HostedCall.started_at, models.HostedCall.id)
    query = select(models.HostedCall).where(models.HostedCall.user_id == user_id)
    if before is not None:
        query = query.where(tuple_(*order) < tuple_(*before))
    return list(session.scalars(query.order_by(*(c.desc() for c in order)).limit(limit)))
