"""The safety plan (spec 013): the six sections of the Stanley-Brown Safety Planning
Intervention, each a list of short free-text items. Tier 0: never shown to a model or logged."""

from datetime import datetime
from typing import NamedTuple

SECTIONS = (
    "warning_signs",
    "coping_strategies",
    "distractions",
    "people_to_ask",
    "professionals",
    "safe_environment",
)
MAX_ITEMS = 20
# Counted in Unicode code points, as Python's len() does; the web app counts the same way.
MAX_ITEM_LENGTH = 300


class SavedPlan(NamedTuple):
    """A stored plan: every section, in order, and when it was last saved."""

    sections: dict[str, list[str]]
    updated_at: datetime
