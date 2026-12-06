"""The safety plan (spec 013): one plan per person, Tier 0, never logged or sent to a model."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field, StrictStr, StringConstraints

from lumen.api.dependencies import ContainerDep, CurrentUser, UserDb
from lumen.api.errors import error_responses
from lumen.db.repository import delete_safety_plan, get_safety_plan, save_safety_plan
from lumen.domain.safety_plan import MAX_ITEM_LENGTH, MAX_ITEMS, SECTIONS

router = APIRouter(prefix="/api")

# Trimmed before the checks (Q15); max_length counts code points, like the web app.
Item = Annotated[
    StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_ITEM_LENGTH)
]
Section = Annotated[list[Item], Field(max_length=MAX_ITEMS)]


class Sections(BaseModel):
    """The six Stanley-Brown sections (spec 013 §2.1), in order. All six are required."""

    model_config = ConfigDict(extra="forbid")

    warning_signs: Section
    coping_strategies: Section
    distractions: Section
    people_to_ask: Section
    professionals: Section
    safe_environment: Section


class SafetyPlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: Sections


class SafetyPlanOut(BaseModel):
    sections: Sections
    # None when the person has no plan.
    updated_at: datetime | None


def _out(user: CurrentUser, db: UserDb) -> SafetyPlanOut:
    saved = get_safety_plan(db, user.user_id)
    if saved is None:
        return SafetyPlanOut(sections=Sections(**{key: [] for key in SECTIONS}), updated_at=None)
    return SafetyPlanOut(sections=Sections(**saved.sections), updated_at=saved.updated_at)


@router.get("/safety-plan", responses=error_responses(401))
def read_safety_plan(user: CurrentUser, db: UserDb) -> SafetyPlanOut:
    return _out(user, db)


@router.put("/safety-plan", responses=error_responses(401, 403, 415, 422))
def write_safety_plan(
    body: SafetyPlanIn, user: CurrentUser, db: UserDb, container: ContainerDep
) -> SafetyPlanOut:
    """Replaces the whole plan. Six empty sections delete it (Q16)."""
    save_safety_plan(db, user.user_id, body.sections.model_dump(), container.clock())
    return _out(user, db)


@router.delete("/safety-plan", status_code=204, responses=error_responses(401, 403))
def remove_safety_plan(user: CurrentUser, db: UserDb) -> Response:
    """Deletes the plan. Deleting when there is none succeeds too."""
    delete_safety_plan(db, user.user_id)
    return Response(status_code=204)
