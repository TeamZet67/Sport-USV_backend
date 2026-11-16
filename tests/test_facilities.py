"""Tests for the ``/api/v1/facilities`` endpoints."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

BASE_URL = "/api/v1/facilities"


@pytest.fixture
def client(client: TestClient, admin_headers: dict[str, str]) -> TestClient:
    """Run the facility tests as an administrator."""
    client.headers.update(admin_headers)
    return client


VALID_FACILITY: dict[str, Any] = {
    "name": "Sală de test",
    "type": "GYM",
    "description": "Facilitate creată de teste",
    "location": "Corp T",
    "capacity": 12,
    "slotDurationMinutes": 30,
    "isActive": True,
    "imageUrl": None,
}


def _create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post(BASE_URL, json={**VALID_FACILITY, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def _add_booking(
    db_session: Session, facility_id: int, booking_date: date, status: str
) -> None:
    user_id = db_session.execute(
        text(
            "INSERT INTO users (email, password_hash, first_name, last_name)"
            " VALUES ('pytest.user@student.usv.ro', 'x', 'Py', 'Test')"
            " RETURNING id"
        )
    ).scalar_one()
    db_session.execute(
        text(
            "INSERT INTO bookings (user_id, facility_id, booking_date,"
            " start_time, end_time, status)"
            " VALUES (:user_id, :facility_id, :booking_date,"
            " '10:00', '11:00', :status)"
        ),
        {
            "user_id": user_id,
            "facility_id": facility_id,
            "booking_date": booking_date,
            "status": status,
        },
    )


def _assert_error(body: dict[str, Any], status: int, error: str) -> None:
    assert body["status"] == status
    assert body["error"] == error
    assert body["message"]
    assert body["timestamp"]


def test_health(client: TestClient) -> None:
    """The health endpoint reports that the service is up."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_facilities_ordered_by_id(client: TestClient) -> None:
    """Listing returns all facilities in ascending id order."""
    response = client.get(BASE_URL)
    assert response.status_code == 200
    ids = [facility["id"] for facility in response.json()]
    assert ids
    assert ids == sorted(ids)


def test_list_facilities_with_filters(client: TestClient) -> None:
    """Type and active filters are applied together."""
    created = _create(client, type="POOL", isActive=False)
    response = client.get(BASE_URL, params={"type": "POOL", "active": False})
    assert response.status_code == 200
    facilities = response.json()
    assert created["id"] in [facility["id"] for facility in facilities]
    assert all(f["type"] == "POOL" for f in facilities)
    assert all(f["isActive"] is False for f in facilities)


def test_list_facilities_rejects_unknown_type(client: TestClient) -> None:
    """An unknown type filter is a validation error."""
    response = client.get(BASE_URL, params={"type": "STADIUM"})
    assert response.status_code == 400
    _assert_error(response.json(), 400, "Bad Request")


def test_create_facility(client: TestClient) -> None:
    """Creating a facility returns it with an id and camelCase fields."""
    created = _create(client)
    assert isinstance(created["id"], int)
    for field, value in VALID_FACILITY.items():
        assert created[field] == value


def test_create_facility_defaults_to_active(client: TestClient) -> None:
    """``isActive`` defaults to true when omitted."""
    payload = {k: v for k, v in VALID_FACILITY.items() if k != "isActive"}
    response = client.post(BASE_URL, json=payload)
    assert response.status_code == 201
    assert response.json()["isActive"] is True


def test_get_facility(client: TestClient) -> None:
    """A created facility can be read back by id."""
    created = _create(client)
    response = client.get(f"{BASE_URL}/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_facility_returns_404(client: TestClient) -> None:
    """Reading an unknown facility returns the error format."""
    response = client.get(f"{BASE_URL}/999999")
    assert response.status_code == 404
    _assert_error(response.json(), 404, "Not Found")


def test_update_facility(client: TestClient) -> None:
    """PUT replaces the facility data."""
    created = _create(client)
    changes = {
        **VALID_FACILITY,
        "name": "Sală renovată",
        "capacity": 20,
        "isActive": False,
    }
    response = client.put(f"{BASE_URL}/{created['id']}", json=changes)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Sală renovată"
    assert body["capacity"] == 20
    assert body["isActive"] is False
    assert client.get(f"{BASE_URL}/{created['id']}").json() == body


def test_update_missing_facility_returns_404(client: TestClient) -> None:
    """Updating an unknown facility returns 404."""
    response = client.put(f"{BASE_URL}/999999", json=VALID_FACILITY)
    assert response.status_code == 404
    _assert_error(response.json(), 404, "Not Found")


def test_delete_facility(client: TestClient) -> None:
    """A facility without bookings is deleted."""
    created = _create(client)
    response = client.delete(f"{BASE_URL}/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"{BASE_URL}/{created['id']}").status_code == 404


def test_delete_missing_facility_returns_404(client: TestClient) -> None:
    """Deleting an unknown facility returns 404."""
    response = client.delete(f"{BASE_URL}/999999")
    assert response.status_code == 404
    _assert_error(response.json(), 404, "Not Found")


def test_create_invalid_facility_returns_400(client: TestClient) -> None:
    """Invalid input is rejected with 400 and the error format."""
    response = client.post(
        BASE_URL,
        json={
            **VALID_FACILITY,
            "name": "",
            "type": "STADIUM",
            "capacity": 0,
            "slotDurationMinutes": 10,
        },
    )
    assert response.status_code == 400
    body = response.json()
    _assert_error(body, 400, "Bad Request")
    for field in ("name", "type", "capacity", "slotDurationMinutes"):
        assert field in body["message"]


def test_create_without_required_fields_returns_400(
    client: TestClient,
) -> None:
    """Missing required fields are reported as 400."""
    response = client.post(BASE_URL, json={"name": "Doar nume"})
    assert response.status_code == 400
    _assert_error(response.json(), 400, "Bad Request")


def test_delete_with_upcoming_accepted_booking_returns_409(
    client: TestClient, db_session: Session
) -> None:
    """Upcoming accepted bookings block the deletion."""
    created = _create(client)
    _add_booking(
        db_session, created["id"], date.today() + timedelta(days=7), "ACCEPTED"
    )
    response = client.delete(f"{BASE_URL}/{created['id']}")
    assert response.status_code == 409
    body = response.json()
    _assert_error(body, 409, "Conflict")
    assert "rezervări viitoare" in body["message"]


def test_delete_with_past_booking_returns_409(
    client: TestClient, db_session: Session
) -> None:
    """Any booking blocks the deletion through the foreign key."""
    created = _create(client)
    _add_booking(
        db_session,
        created["id"],
        date.today() - timedelta(days=30),
        "CANCELLED",
    )
    response = client.delete(f"{BASE_URL}/{created['id']}")
    assert response.status_code == 409
    body = response.json()
    _assert_error(body, 409, "Conflict")
    assert body["message"] == (
        "Facilitatea are rezervări și nu poate fi ștearsă; dezactivați-o."
    )
    assert client.get(f"{BASE_URL}/{created['id']}").status_code == 200
