"""Spec 012, PR 1: the privacy settings API and the audit log API (AC-4, AC-5, AC-11)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from lumen.api.app import create_app
from lumen.api.dependencies import Container
from lumen.api.event_log import EventLog
from lumen.config import Settings
from lumen.privacy.hosted import HostedGateway, HostedUnavailableError, Reason
from lumen.privacy.redaction import Redactor
from tests.api.client import EMAIL, NewClient, csrf, error_code, register
from tests.api.conftest import FakeClock
from tests.privacy.test_hosted import FEATURE, INSTRUCTIONS, FakeHostedModel
from tests.privacy.test_redaction import FakeDetector

PRIVACY = "/api/settings/privacy"


def put(client: TestClient, local_only: bool) -> dict[str, bool]:
    response = client.put(PRIVACY, json={"local_only": local_only}, headers=csrf(client))
    assert response.status_code == 200
    body: dict[str, bool] = response.json()
    return body


def user_id(engine: Engine, email: str = EMAIL) -> uuid.UUID:
    with engine.connect() as conn:
        found = conn.scalar(text("SELECT id FROM users WHERE email = :email"), {"email": email})
    assert isinstance(found, uuid.UUID)
    return found


def test_ac5_a_new_person_starts_local_only_and_can_turn_it_off(new_client: NewClient) -> None:
    client = new_client()
    assert register(client).status_code == 201

    assert client.get(PRIVACY).json() == {"local_only": True, "server_local_only": False}
    assert put(client, False) == {"local_only": False, "server_local_only": False}
    assert client.get(PRIVACY).json() == {"local_only": False, "server_local_only": False}


def test_the_servers_switch_is_reported_and_the_persons_choice_still_saved(
    clean_db: Engine, clock: FakeClock, test_settings: Callable[..., Settings]
) -> None:
    app = create_app(test_settings(local_only_mode=True), clock=clock)
    with TestClient(app, base_url="https://testserver") as client:
        assert register(client).status_code == 201
        assert put(client, False) == {"local_only": False, "server_local_only": True}
        assert client.get(PRIVACY).json() == {"local_only": False, "server_local_only": True}


def test_ac4_turning_local_only_on_blocks_the_very_next_call(
    app: FastAPI, new_client: NewClient, clean_db: Engine, clock: FakeClock
) -> None:
    client = new_client()
    assert register(client).status_code == 201
    owner = user_id(clean_db)
    text_ = "Ana called."
    container: Container = app.state.container
    model = FakeHostedModel()
    gateway = HostedGateway(
        sessions=container.app_sessions,
        redactor=Redactor(FakeDetector()),
        model=model,
        server_local_only=False,
        clock=clock,
        log=EventLog(clock, lambda line: None),
    )

    put(client, False)
    gateway.ask(owner=owner, feature=FEATURE, instructions=INSTRUCTIONS, text=text_)
    put(client, True)
    try:
        gateway.ask(owner=owner, feature=FEATURE, instructions=INSTRUCTIONS, text=text_)
    except HostedUnavailableError as error:
        assert error.reason is Reason.LOCAL_ONLY
    else:
        raise AssertionError("the call after turning local-only on was sent")
    assert len(model.calls) == 1


def insert_calls(engine: Engine, owner: uuid.UUID, times: list[datetime]) -> list[str]:
    ids = [str(uuid.uuid4()) for _ in times]
    with engine.begin() as conn:
        for call_id, started in zip(ids, times, strict=True):
            conn.execute(
                text(
                    "INSERT INTO hosted_calls (id, user_id, started_at, feature, outcome, "
                    "provider, model, placeholder_counts, sent_text) VALUES (:id, :owner, "
                    ":started, 'rehydration_measurement', 'sent', 'p', 'm', '{}', :sent)"
                ),
                {"id": call_id, "owner": owner, "started": started, "sent": f"text {call_id}"},
            )
    return ids


def test_ac11_the_audit_log_pages_through_only_the_persons_rows(
    new_client: NewClient, clean_db: Engine
) -> None:
    client, other = new_client(), new_client()
    assert register(client).status_code == 201
    assert register(other, "other@example.com").status_code == 201
    start = datetime(2026, 12, 1, tzinfo=UTC)
    # Newest first: rows 50 and 51 share a time, so a cursor on time alone would lose one.
    times = [start + timedelta(minutes=60 - i) for i in range(49)] + [start, start]
    mine = insert_calls(clean_db, user_id(clean_db), times)
    theirs = insert_calls(clean_db, user_id(clean_db, "other@example.com"), [start])

    first = client.get("/api/hosted-calls").json()
    assert len(first["calls"]) == 50 and first["next"] is not None
    second = client.get("/api/hosted-calls", params={"cursor": first["next"]}).json()
    assert second["next"] is None

    calls = first["calls"] + second["calls"]
    assert sorted(c["id"] for c in calls) == sorted(mine)
    assert [c["started_at"] for c in calls] == sorted(
        (c["started_at"] for c in calls), reverse=True
    )
    assert theirs[0] not in {c["id"] for c in calls}
    newest = calls[0]
    assert newest == {
        "id": mine[0],
        "started_at": "2026-12-01T01:00:00Z",
        "feature": "rehydration_measurement",
        "outcome": "sent",
        "model": "m",
        "sent_text": f"text {mine[0]}",
    }


def test_a_malformed_cursor_is_refused(new_client: NewClient) -> None:
    client = new_client()
    assert register(client).status_code == 201
    response = client.get("/api/hosted-calls", params={"cursor": "not-a-cursor"})
    assert error_code(response) == (422, "invalid_cursor")
