from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = "sqlite:///./test_viewings.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


client = TestClient(app)


def _future(minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200


def test_create_viewing_success():
    resp = client.post(
        "/viewings",
        json={
            "lead_id": "lead-1",
            "property_id": "prop-1",
            "agent_id": "agent-1",
            "scheduled_at": _future(60),
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "scheduled"
    assert body["duration_minutes"] == 60


def test_create_viewing_missing_field_returns_400():
    resp = client.post(
        "/viewings",
        json={"lead_id": "lead-1", "property_id": "prop-1"},
    )
    assert resp.status_code == 400


def test_create_viewing_past_date_returns_400():
    resp = client.post(
        "/viewings",
        json={
            "lead_id": "lead-1",
            "property_id": "prop-1",
            "agent_id": "agent-1",
            "scheduled_at": _future(-60),
        },
    )
    assert resp.status_code == 400


def test_double_booking_same_agent_returns_409():
    payload = {
        "lead_id": "lead-1",
        "property_id": "prop-1",
        "agent_id": "agent-1",
        "scheduled_at": _future(60),
        "duration_minutes": 60,
    }
    first = client.post("/viewings", json=payload)
    assert first.status_code == 201

    conflicting = dict(payload, lead_id="lead-2", property_id="prop-2")
    second = client.post("/viewings", json=conflicting)
    assert second.status_code == 409


def test_get_viewing_not_found_returns_404():
    resp = client.get("/viewings/does-not-exist")
    assert resp.status_code == 404


def test_update_status_and_invalid_transition():
    created = client.post(
        "/viewings",
        json={
            "lead_id": "lead-1",
            "property_id": "prop-1",
            "agent_id": "agent-1",
            "scheduled_at": _future(60),
        },
    ).json()
    viewing_id = created["id"]

    completed = client.patch(f"/viewings/{viewing_id}/status", json={"status": "completed"})
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    invalid = client.patch(f"/viewings/{viewing_id}/status", json={"status": "scheduled"})
    assert invalid.status_code == 409


def test_delete_viewing():
    created = client.post(
        "/viewings",
        json={
            "lead_id": "lead-1",
            "property_id": "prop-1",
            "agent_id": "agent-1",
            "scheduled_at": _future(60),
        },
    ).json()
    viewing_id = created["id"]

    resp = client.delete(f"/viewings/{viewing_id}")
    assert resp.status_code == 204

    resp = client.get(f"/viewings/{viewing_id}")
    assert resp.status_code == 404
