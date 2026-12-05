"""Spec 012 §2.5: the re-hydration measurement counts placeholder forms correctly. The rule is
decided from these counts, so a miscount would choose the wrong rule."""

from lumen.privacy.placeholder_forms import PlaceholderForms, count_forms

SENT = "[PERSON_1] e a [PERSON_2] foram ao [PLACE_1] em [DATE_1] com [ORG_1]."


def test_every_form_is_counted_once_and_kept_as_written() -> None:
    reply = (
        "[PERSON_1] and [PERSON_1] again, then Person 2 and [place_1], "
        "a new [PERSON_3] and Person 4, a translated [PESSOA_2], and (ORG_1)."
    )
    assert count_forms(SENT, reply) == PlaceholderForms(
        issued=5,
        exact=2,
        variants=("Person 2", "[place_1]", "(ORG_1)"),
        # Never issued, so nothing to put back, whatever the form.
        invented=("[PERSON_3]", "Person 4"),
        dropped=("[DATE_1]",),
        other_brackets=("[PESSOA_2]",),
    )


def test_a_reply_that_keeps_every_placeholder_exactly_has_nothing_else() -> None:
    reply = "[PERSON_1], [PERSON_2], [PLACE_1], [DATE_1] e [ORG_1]."
    assert count_forms(SENT, reply) == PlaceholderForms(
        issued=5, exact=5, variants=(), invented=(), dropped=(), other_brackets=()
    )
