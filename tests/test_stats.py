"""Tests for the administrator statistics (KAN-61, KAN-62)."""

import datetime as dt
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.services.stats_service import InvalidPeriodError, resolve_period
from tests.factories import create_facility, future_monday

OCCUPANCY_URL = "/api/v1/stats/occupancy"
CSV_URL = "/api/v1/stats/bookings.csv"
BOOKINGS_URL = "/api/v1/bookings"

# A week far from the seed data and from other tests.
MONDAY = future_monday(weeks_ahead=60)
SUNDAY = MONDAY + dt.timedelta(days=6)
WEEK = {"from": MONDAY.isoformat(), "to": SUNDAY.isoformat()}


@pytest.fixture
def facility(db_session: Session) -> Facility:
    """Return a facility open every day, 08:00-12:00 (28 hours a week)."""
    return create_facility(db_session)


def _book(
    client: TestClient,
    headers: dict[str, str],
    facility: Facility,
    start: str,
    notes: str | None = None,
) -> dict[str, Any]:
    hour = int(start[:2])
    response = client.post(
        BOOKINGS_URL,
        json={
            "facilityId": facility.id,
            "bookingDate": MONDAY.isoformat(),
            "startTime": start,
            "endTime": f"{hour + 1:02d}:00",
            "notes": notes,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def week_of_bookings(
    client: TestClient,
    facility: Facility,
    student_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    """One booking of each status on Monday 08:00-12:00."""
    rejected = _book(client, student_headers, facility, "08:00")
    _book(client, student_headers, facility, "09:00")
    accepted = _book(
        client, student_headers, facility, "10:00", notes="=SUM(A1:A9)"
    )
    cancelled = _book(client, student_headers, facility, "11:00")
    review = f"{BOOKINGS_URL}/{{}}/status"
    client.put(
        review.format(accepted["id"]),
        json={"status": "ACCEPTED"},
        headers=admin_headers,
    )
    client.put(
        review.format(rejected["id"]),
        json={"status": "REJECTED", "rejectionReason": "Competiție"},
        headers=admin_headers,
    )
    client.delete(f"{BOOKINGS_URL}/{cancelled['id']}", headers=student_headers)


@pytest.mark.usefixtures("week_of_bookings")
def test_occupancy_per_facility(
    client: TestClient, facility: Facility, admin_headers: dict[str, str]
) -> None:
    """Open hours come from the schedule, booked hours from active bookings."""
    response = client.get(OCCUPANCY_URL, params=WEEK, headers=admin_headers)
    assert response.status_code == 200, response.text
    report = response.json()
    row = next(
        f for f in report["facilities"] if f["facilityId"] == facility.id
    )
    assert row["openHours"] == 28
    assert row["bookedHours"] == 2
    assert row["occupancyPercent"] == 7.1
    assert row["bookings"] == {
        "pending": 1,
        "accepted": 1,
        "rejected": 1,
        "cancelled": 1,
    }
    assert report["dateFrom"] == MONDAY.isoformat()
    assert report["dateTo"] == SUNDAY.isoformat()


@pytest.mark.usefixtures("week_of_bookings")
def test_occupancy_by_hour_counts_active_bookings(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Only pending and accepted bookings count per starting hour."""
    report = client.get(
        OCCUPANCY_URL, params=WEEK, headers=admin_headers
    ).json()
    by_hour = {b["hour"]: b["bookings"] for b in report["byHour"]}
    assert len(by_hour) == 24
    assert by_hour[8] == 0
    assert by_hour[9] == 1
    assert by_hour[10] == 1
    assert by_hour[11] == 0


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"from": "2030-01-10", "to": "2030-01-01"}, "după data de început"),
        ({"from": "2030-01-01", "to": "2031-02-05"}, "cel mult 366"),
    ],
)
def test_invalid_period_is_rejected(
    client: TestClient,
    admin_headers: dict[str, str],
    params: dict[str, str],
    message: str,
) -> None:
    """An inverted or too long period gets 400 with a clear message."""
    for url in (OCCUPANCY_URL, CSV_URL):
        response = client.get(url, params=params, headers=admin_headers)
        assert response.status_code == 400
        assert message in response.json()["message"]


def test_stats_are_admin_only(
    client: TestClient, student_headers: dict[str, str]
) -> None:
    """Students get 403 and anonymous callers 401."""
    for url in (OCCUPANCY_URL, CSV_URL):
        assert client.get(url, headers=student_headers).status_code == 403
        assert client.get(url).status_code == 401


@pytest.mark.usefixtures("week_of_bookings")
def test_csv_export(
    client: TestClient, facility: Facility, admin_headers: dict[str, str]
) -> None:
    """The export opens in Excel and cannot run formulas."""
    response = client.get(CSV_URL, params=WEEK, headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == (
        f'attachment; filename="rezervari_{MONDAY}_{SUNDAY}.csv"'
    )
    body = response.content.decode("utf-8")
    assert body.startswith("﻿ID;Facilitate;Student;Email;Data")
    lines = body.lstrip("﻿").strip().split("\r\n")
    rows = [line.split(";") for line in lines[1:]]
    assert len(rows) == 4
    assert [r[5] for r in rows] == ["08:00", "09:00", "10:00", "11:00"]
    assert [r[7] for r in rows] == [
        "Respinsă",
        "În așteptare",
        "Acceptată",
        "Anulată",
    ]
    assert rows[0][8] == "Competiție"
    assert rows[2][9] == "'=SUM(A1:A9)"
    assert all(r[1] == facility.name for r in rows)


def test_default_period_is_last_30_days() -> None:
    """Without bounds the period ends today and lasts 30 days."""
    today = dt.date(2026, 12, 10)
    assert resolve_period(None, None, today=today) == (
        dt.date(2026, 11, 11),
        today,
    )
    start = dt.date(2026, 1, 1)
    assert resolve_period(start, None) == (start, dt.date(2026, 1, 30))
    with pytest.raises(InvalidPeriodError):
        resolve_period(dt.date(2026, 1, 2), dt.date(2026, 1, 1))
