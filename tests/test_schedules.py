"""Tests for the schedule and availability endpoints."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import create_facility, future_monday

BASE_URL = "/api/v1/facilities"


def test_list_schedules_ordered_by_day(
    client: TestClient, db_session: Session
) -> None:
    """The schedule is returned for every open day, in order."""
    facility = create_facility(db_session, days=range(3, 0, -1))
    response = client.get(f"{BASE_URL}/{facility.id}/schedules")
    assert response.status_code == 200
    body = response.json()
    assert [item["dayOfWeek"] for item in body] == [1, 2, 3]
    assert body[0]["openTime"] == "08:00"
    assert body[0]["closeTime"] == "12:00"


def test_list_schedules_of_missing_facility(client: TestClient) -> None:
    """An unknown facility returns 404."""
    assert client.get(f"{BASE_URL}/999999/schedules").status_code == 404


def test_replace_schedules(
    client: TestClient, db_session: Session, admin_headers: dict[str, str]
) -> None:
    """An administrator replaces the whole weekly schedule."""
    facility = create_facility(db_session)
    response = client.put(
        f"{BASE_URL}/{facility.id}/schedules",
        json=[{"dayOfWeek": 6, "openTime": "10:00", "closeTime": "14:00"}],
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": response.json()[0]["id"],
            "facilityId": facility.id,
            "dayOfWeek": 6,
            "openTime": "10:00",
            "closeTime": "14:00",
        }
    ]


def test_replace_schedules_validation(
    client: TestClient, db_session: Session, admin_headers: dict[str, str]
) -> None:
    """Closing before opening and duplicate days return 400."""
    facility = create_facility(db_session)
    url = f"{BASE_URL}/{facility.id}/schedules"
    day = {"dayOfWeek": 1, "openTime": "10:00", "closeTime": "12:00"}
    reversed_hours = {**day, "openTime": "13:00"}
    for payload in ([reversed_hours], [day, day]):
        response = client.put(url, json=payload, headers=admin_headers)
        assert response.status_code == 400


def test_replace_schedules_requires_admin(
    client: TestClient, db_session: Session, student_headers: dict[str, str]
) -> None:
    """Students cannot change the schedule."""
    facility = create_facility(db_session)
    response = client.put(
        f"{BASE_URL}/{facility.id}/schedules",
        json=[],
        headers=student_headers,
    )
    assert response.status_code == 403


def test_availability_lists_slots(
    client: TestClient, db_session: Session
) -> None:
    """Slots follow the schedule and the slot duration."""
    facility = create_facility(db_session)
    day = future_monday()
    response = client.get(
        f"{BASE_URL}/{facility.id}/availability",
        params={"date": day.isoformat()},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == day.isoformat()
    assert [slot["startTime"] for slot in body["slots"]] == [
        "08:00",
        "09:00",
        "10:00",
        "11:00",
    ]
    assert all(slot["available"] for slot in body["slots"])
    assert body["suggestedDates"] == []


def test_availability_suggests_other_days_when_closed(
    client: TestClient, db_session: Session
) -> None:
    """A closed day has no slots and suggests the next open days."""
    facility = create_facility(db_session, days=range(1, 2))
    monday = future_monday()
    sunday = monday - timedelta(days=1)
    response = client.get(
        f"{BASE_URL}/{facility.id}/availability",
        params={"date": sunday.isoformat()},
    )
    body = response.json()
    assert body["slots"] == []
    assert body["suggestedDates"][0] == monday.isoformat()


def test_availability_of_missing_facility(client: TestClient) -> None:
    """An unknown facility returns 404."""
    response = client.get(
        f"{BASE_URL}/999999/availability",
        params={"date": future_monday().isoformat()},
    )
    assert response.status_code == 404


def test_availability_requires_valid_date(
    client: TestClient, db_session: Session
) -> None:
    """A malformed date returns 400."""
    facility = create_facility(db_session)
    response = client.get(
        f"{BASE_URL}/{facility.id}/availability", params={"date": "maine"}
    )
    assert response.status_code == 400
