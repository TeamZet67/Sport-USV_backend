"""Tests for the booking and notification endpoints."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.models.user import User
from tests.conftest import bearer
from tests.factories import create_facility, future_monday

BOOKINGS_URL = "/api/v1/bookings"
NOTIFICATIONS_URL = "/api/v1/notifications"


@pytest.fixture
def facility(db_session: Session) -> Facility:
    """Return a facility open every day, 08:00-12:00."""
    return create_facility(db_session)


def _payload(facility: Facility, **overrides: Any) -> dict[str, Any]:
    return {
        "facilityId": facility.id,
        "bookingDate": future_monday().isoformat(),
        "startTime": "09:00",
        "endTime": "10:00",
        "notes": "Antrenament",
        **overrides,
    }


def _book(
    client: TestClient,
    headers: dict[str, str],
    facility: Facility,
    **overrides: Any,
) -> dict[str, Any]:
    response = client.post(
        BOOKINGS_URL, json=_payload(facility, **overrides), headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_booking_is_pending(
    client: TestClient, facility: Facility, student_headers: dict[str, str]
) -> None:
    """A new booking starts as PENDING and occupies its slot."""
    booking = _book(client, student_headers, facility)
    assert booking["status"] == "PENDING"
    assert booking["facilityName"] == "Teren pytest"
    assert booking["studentEmail"].endswith("@student.usv.ro")
    assert booking["startTime"] == "09:00"

    availability = client.get(
        f"/api/v1/facilities/{facility.id}/availability",
        params={"date": booking["bookingDate"]},
    ).json()
    taken = [slot for slot in availability["slots"] if not slot["available"]]
    assert [slot["startTime"] for slot in taken] == ["09:00"]


def test_create_booking_requires_login(
    client: TestClient, facility: Facility
) -> None:
    """Anonymous requests return 401."""
    response = client.post(BOOKINGS_URL, json=_payload(facility))
    assert response.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"startTime": "09:30", "endTime": "10:30"},
        {"startTime": "11:00", "endTime": "13:00"},
        {"startTime": "10:00", "endTime": "09:00"},
        {"bookingDate": "2020-01-06"},
    ],
)
def test_create_booking_rejects_invalid_intervals(
    client: TestClient,
    facility: Facility,
    student_headers: dict[str, str],
    overrides: dict[str, str],
) -> None:
    """Intervals outside the slots or in the past return 400."""
    response = client.post(
        BOOKINGS_URL,
        json=_payload(facility, **overrides),
        headers=student_headers,
    )
    assert response.status_code == 400


def test_create_booking_on_closed_or_inactive_facility(
    client: TestClient, db_session: Session, student_headers: dict[str, str]
) -> None:
    """Closed days and inactive facilities cannot be booked."""
    closed = create_facility(db_session, days=range(2, 8))
    inactive = create_facility(db_session, is_active=False)
    for facility in (closed, inactive):
        response = client.post(
            BOOKINGS_URL, json=_payload(facility), headers=student_headers
        )
        assert response.status_code == 400


def test_create_booking_for_taken_slot_conflicts(
    client: TestClient,
    facility: Facility,
    make_user: Callable[..., User],
) -> None:
    """A second booking for the same slot returns 409."""
    _book(client, bearer(make_user()), facility)
    response = client.post(
        BOOKINGS_URL, json=_payload(facility), headers=bearer(make_user())
    )
    assert response.status_code == 409


def test_students_see_only_their_bookings(
    client: TestClient,
    facility: Facility,
    make_user: Callable[..., User],
    admin_headers: dict[str, str],
) -> None:
    """Students list and read only their own bookings; admins see all."""
    ana, ion = bearer(make_user()), bearer(make_user())
    own = _book(client, ana, facility)
    other = _book(client, ion, facility, startTime="10:00", endTime="11:00")

    listed = client.get(BOOKINGS_URL, headers=ana).json()
    assert [booking["id"] for booking in listed] == [own["id"]]
    assert (
        client.get(f"{BOOKINGS_URL}/{other['id']}", headers=ana).status_code
        == 403
    )

    pending = client.get(
        BOOKINGS_URL,
        params={"status": "PENDING", "facilityId": facility.id},
        headers=admin_headers,
    ).json()
    assert {booking["id"] for booking in pending} == {own["id"], other["id"]}


def test_cancel_booking(
    client: TestClient,
    facility: Facility,
    make_user: Callable[..., User],
) -> None:
    """Only the owner cancels, once, and the slot becomes free."""
    owner, stranger = bearer(make_user()), bearer(make_user())
    booking = _book(client, owner, facility)
    url = f"{BOOKINGS_URL}/{booking['id']}"

    assert client.delete(url, headers=stranger).status_code == 403
    assert client.delete(url, headers=owner).status_code == 204
    assert client.get(url, headers=owner).json()["status"] == "CANCELLED"
    assert client.delete(url, headers=owner).status_code == 409
    _book(client, stranger, facility)


def test_cancel_missing_booking(
    client: TestClient, student_headers: dict[str, str]
) -> None:
    """Cancelling an unknown booking returns 404."""
    response = client.delete(f"{BOOKINGS_URL}/999999", headers=student_headers)
    assert response.status_code == 404


def test_accept_booking_notifies_student(
    client: TestClient,
    facility: Facility,
    student_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    """Accepting records the reviewer and creates a notification."""
    booking = _book(client, student_headers, facility)
    url = f"{BOOKINGS_URL}/{booking['id']}/status"

    response = client.put(
        url, json={"status": "ACCEPTED"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ACCEPTED"
    assert response.json()["reviewedBy"] is not None
    assert (
        client.put(
            url, json={"status": "ACCEPTED"}, headers=admin_headers
        ).status_code
        == 409
    )

    notifications = client.get(NOTIFICATIONS_URL, headers=student_headers)
    assert notifications.json()[0]["type"] == "BOOKING_ACCEPTED"
    assert notifications.json()[0]["bookingId"] == booking["id"]


def test_reject_booking_requires_reason(
    client: TestClient,
    facility: Facility,
    student_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    """Rejecting without a reason returns 400; with one it succeeds."""
    booking = _book(client, student_headers, facility)
    url = f"{BOOKINGS_URL}/{booking['id']}/status"

    missing = client.put(
        url, json={"status": "REJECTED"}, headers=admin_headers
    )
    assert missing.status_code == 400

    response = client.put(
        url,
        json={"status": "REJECTED", "rejectionReason": "Eveniment"},
        headers=admin_headers,
    )
    assert response.json()["status"] == "REJECTED"
    assert response.json()["rejectionReason"] == "Eveniment"


def test_review_requires_admin(
    client: TestClient, facility: Facility, student_headers: dict[str, str]
) -> None:
    """Students cannot review bookings."""
    booking = _book(client, student_headers, facility)
    response = client.put(
        f"{BOOKINGS_URL}/{booking['id']}/status",
        json={"status": "ACCEPTED"},
        headers=student_headers,
    )
    assert response.status_code == 403


def test_admin_moves_booking(
    client: TestClient,
    facility: Facility,
    student_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    """Moving a booking checks overlaps and notifies the student."""
    booking = _book(client, student_headers, facility)
    _book(client, admin_headers, facility, startTime="11:00", endTime="12:00")
    url = f"{BOOKINGS_URL}/{booking['id']}"
    day = booking["bookingDate"]

    taken = {"bookingDate": day, "startTime": "11:00", "endTime": "12:00"}
    assert client.put(url, json=taken, headers=admin_headers).status_code == (
        409
    )

    free = {**taken, "startTime": "08:00", "endTime": "09:00"}
    response = client.put(url, json=free, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["startTime"] == "08:00"

    notifications = client.get(NOTIFICATIONS_URL, headers=student_headers)
    assert notifications.json()[0]["type"] == "BOOKING_MODIFIED"


def test_mark_notification_read(
    client: TestClient,
    facility: Facility,
    make_user: Callable[..., User],
    admin_headers: dict[str, str],
) -> None:
    """Users mark their own notifications as read, not others'."""
    student = bearer(make_user())
    booking = _book(client, student, facility)
    client.put(
        f"{BOOKINGS_URL}/{booking['id']}/status",
        json={"status": "ACCEPTED"},
        headers=admin_headers,
    )
    notification = client.get(NOTIFICATIONS_URL, headers=student).json()[0]
    url = f"{NOTIFICATIONS_URL}/{notification['id']}"

    other = bearer(make_user())
    assert (
        client.put(url, json={"isRead": True}, headers=other).status_code
        == 404
    )
    response = client.put(url, json={"isRead": True}, headers=student)
    assert response.json()["isRead"] is True
    unread = client.get(
        NOTIFICATIONS_URL, params={"unread": True}, headers=student
    )
    assert unread.json() == []
