"""Spec 013: the safety plan over HTTP. One plan per person, Tier 0, never logged."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.api.client import NewClient, csrf, error_code, register

SECTIONS = (
    "warning_signs",
    "coping_strategies",
    "distractions",
    "people_to_ask",
    "professionals",
    "safe_environment",
)
EMPTY = {"sections": {key: [] for key in SECTIONS}, "updated_at": None}
MARKER = "marker_private_plan_7q"


@pytest.fixture
def client(new_client: NewClient) -> TestClient:
    logged_in = new_client()
    assert register(logged_in).status_code == 201
    return logged_in


def sections(**items: list[Any]) -> dict[str, list[Any]]:
    return {key: items.get(key, []) for key in SECTIONS}


def put(client: TestClient, body: dict[str, Any]) -> Any:
    return client.put("/api/safety-plan", json={"sections": body}, headers=csrf(client))


def read(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/safety-plan")
    assert response.status_code == 200
    return dict(response.json())


def rows(engine: Engine) -> int:
    with engine.connect() as conn:
        return conn.scalar(text("SELECT count(*) FROM safety_plans")) or 0


def test_ac1_a_new_person_has_six_empty_sections(client: TestClient) -> None:
    assert read(client) == EMPTY


def test_ac2_saved_read_back_trimmed_replaced_and_emptied(
    client: TestClient, engine: Engine
) -> None:
    saved = {
        "sections": sections(people_to_ask=["My sister Rita, 912 345 678"]),
        "updated_at": "2026-10-23T09:00:00Z",  # the fake clock's time
    }
    response = put(client, sections(people_to_ask=["My sister Rita, 912 345 678"]))
    assert (response.status_code, response.json()) == (200, saved)
    assert read(client) == saved

    put(client, sections(warning_signs=["  Rita  ", "Not sleeping"]))
    assert read(client)["sections"] == sections(warning_signs=["Rita", "Not sleeping"])

    response = put(client, sections())
    assert (response.status_code, response.json()) == (200, EMPTY)
    assert read(client) == EMPTY
    assert rows(engine) == 0


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        ({key: [] for key in SECTIONS[1:]}, "a missing key"),
        (sections() | {"hobbies": []}, "an unknown key"),
        (sections(distractions=[""]), "an empty item"),
        (sections(distractions=["   "]), "a whitespace-only item"),
        (sections(distractions=["x" * 300 + "😀"]), "an item of 301 code points"),
        (sections(distractions=["x"] * 21), "a section of 21 items"),
        (sections(distractions=[7]), "a non-string item"),
        (sections() | {"distractions": "walk"}, "a section that isn't a list"),
    ],
)
def test_ac3_invalid_plans_are_refused_and_nothing_is_saved(
    client: TestClient, body: dict[str, Any], problem: str
) -> None:
    before = put(client, sections(coping_strategies=["Walk the dog"])).json()

    assert error_code(put(client, body)) == (422, "invalid_request"), problem
    assert read(client) == before, problem


def test_ac3_a_plan_at_the_limits_is_accepted(client: TestClient) -> None:
    # 300 code points, ending in one that JavaScript counts as two UTF-16 units.
    longest = "x" * 299 + "😀"
    full = sections(distractions=[longest] + [f"item {n}" for n in range(19)])

    assert put(client, full).status_code == 200
    assert read(client)["sections"] == full


def test_ac5_delete_removes_the_plan_and_deleting_nothing_is_fine(
    client: TestClient, engine: Engine
) -> None:
    put(client, sections(professionals=["Dr. Costa"]))

    assert client.delete("/api/safety-plan", headers=csrf(client)).status_code == 204
    assert read(client) == EMPTY
    assert rows(engine) == 0
    assert client.delete("/api/safety-plan", headers=csrf(client)).status_code == 204


def test_ac10_the_plan_is_never_logged_repeated_or_copied(
    client: TestClient, engine: Engine, log_lines: list[str]
) -> None:
    log_lines.clear()
    assert put(client, sections(people_to_ask=[f"{MARKER} 912 345 678"])).status_code == 200
    rejected = put(client, sections(people_to_ask=[MARKER * 40]))

    assert rejected.status_code == 422
    assert MARKER not in rejected.text
    assert log_lines
    assert not [line for line in log_lines if MARKER in line]
    with engine.connect() as conn:
        tables = conn.execute(
            text(
                "SELECT quote_ident(table_schema) || '.' || quote_ident(table_name) "
                "FROM information_schema.tables WHERE table_schema IN ('public', 'auth') "
                "AND table_type = 'BASE TABLE' AND table_name <> 'safety_plans'"
            )
        ).scalars()
        for table in tables:
            found = conn.execute(text(f"SELECT t::text FROM {table} t")).scalars()  # noqa: S608
            assert not [row for row in found if MARKER in row], table


def test_it_needs_a_session_and_a_csrf_token(new_client: NewClient, client: TestClient) -> None:
    assert error_code(new_client().get("/api/safety-plan")) == (401, "not_authenticated")
    unsafe = (
        client.put("/api/safety-plan", json={"sections": sections()}),
        client.delete("/api/safety-plan"),
    )
    assert [response.status_code for response in unsafe] == [403, 403]
