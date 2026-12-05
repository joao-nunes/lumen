"""How a hosted model wrote placeholders back, for the re-hydration measurement (spec 012 §2.5).

Re-hydration maps back exactly the placeholders the gateway issued. This counts what a reply
does instead: exact placeholders, variants of an issued one (`Person 1`, `[person_1]`,
`PERSON_1`), invented ones in any form, and dropped ones (GLOSSARY.md). The rule follows
these counts (Q11).
"""

import re
from dataclasses import dataclass

from lumen.privacy.rules import IdentifierType

_TYPES = "|".join(IdentifierType)
_EXACT = re.compile(rf"\[({_TYPES})_(\d+)\]")
# A type and a number in any other case, brackets or separator, or with none.
_LOOSE = re.compile(rf"[\[({{<]?\b({_TYPES})[ _-]?(\d+)\b[\])}}>]?", re.IGNORECASE)
# Bracketed text that is neither, such as a translated `[PESSOA_1]`, listed to read by hand.
_BRACKETED = re.compile(r"\[[^\[\]\n]{1,40}\]")


@dataclass(frozen=True, slots=True)
class PlaceholderForms:
    issued: int
    exact: int
    variants: tuple[str, ...]
    invented: tuple[str, ...]
    dropped: tuple[str, ...]
    other_brackets: tuple[str, ...]


def count_forms(sent: str, reply: str) -> PlaceholderForms:
    """Each placeholder form in `reply`, against the placeholders issued in `sent`."""
    issued = {m[0] for m in _EXACT.finditer(sent)}
    taken: list[tuple[int, int]] = []
    seen: set[str] = set()

    exact, invented = 0, []
    for m in _EXACT.finditer(reply):
        taken.append(m.span())
        if m[0] in issued:
            exact += 1
            seen.add(m[0])
        else:
            invented.append(m[0])

    variants = []
    for m in _LOOSE.finditer(reply):
        if _overlaps(m.span(), taken):
            continue
        taken.append(m.span())
        meant = f"[{m[1].upper()}_{int(m[2])}]"
        # A form of a placeholder that was never issued stands for nothing: it's invented.
        if meant in issued:
            variants.append(m[0])
            seen.add(meant)
        else:
            invented.append(m[0])

    others = [m[0] for m in _BRACKETED.finditer(reply) if not _overlaps(m.span(), taken)]
    return PlaceholderForms(
        issued=len(issued),
        exact=exact,
        variants=tuple(variants),
        invented=tuple(invented),
        dropped=tuple(sorted(issued - seen)),
        other_brackets=tuple(others),
    )


def _overlaps(span: tuple[int, int], taken: list[tuple[int, int]]) -> bool:
    return any(span[0] < end and start < span[1] for start, end in taken)
