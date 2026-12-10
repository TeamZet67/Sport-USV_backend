"""Aggregate queries for the administrator statistics (KAN-61, KAN-62)."""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class FacilityRow:
    """A facility as listed in the statistics."""

    id: int
    name: str
    type: str
    is_active: bool


@dataclass(frozen=True)
class StatusTotals:
    """Bookings of one facility with one status in the period."""

    facility_id: int
    status: str
    count: int
    hours: float


@dataclass(frozen=True)
class ExportRow:
    """One booking as written to the CSV export."""

    id: int
    facility: str
    student: str
    email: str
    booking_date: dt.date
    start_time: dt.time
    end_time: dt.time
    status: str
    rejection_reason: str | None
    notes: str | None
    created_at: dt.datetime


class StatsRepository:
    """Read-only aggregate queries over facilities, schedules and bookings."""

    def __init__(self, db: Session) -> None:
        """Create the repository on top of a database session."""
        self.db = db

    def facilities(self) -> list[FacilityRow]:
        """Return every facility, ordered by id."""
        rows = self.db.execute(
            text(
                "SELECT id, name, type, is_active FROM facilities ORDER BY id"
            )
        )
        return [FacilityRow(*row) for row in rows]

    def open_hours(self, start: dt.date, end: dt.date) -> dict[int, float]:
        """Return the hours each facility is open between the two dates."""
        rows = self.db.execute(
            text(
                """
                SELECT s.facility_id,
                       SUM(EXTRACT(EPOCH FROM s.close_time - s.open_time))
                           / 3600.0
                FROM generate_series(
                         CAST(:start AS date), CAST(:end AS date),
                         INTERVAL '1 day'
                     ) AS day
                JOIN facility_schedules s
                  ON s.day_of_week = EXTRACT(ISODOW FROM day)
                GROUP BY s.facility_id
                """
            ),
            {"start": start, "end": end},
        )
        return {facility_id: float(hours) for facility_id, hours in rows}

    def status_totals(
        self, start: dt.date, end: dt.date
    ) -> list[StatusTotals]:
        """Return booking counts and hours per facility and status."""
        rows = self.db.execute(
            text(
                """
                SELECT facility_id, status, COUNT(*),
                       SUM(EXTRACT(EPOCH FROM end_time - start_time))
                           / 3600.0
                FROM bookings
                WHERE booking_date BETWEEN :start AND :end
                GROUP BY facility_id, status
                """
            ),
            {"start": start, "end": end},
        )
        return [
            StatusTotals(facility_id, status, count, float(hours))
            for facility_id, status, count, hours in rows
        ]

    def active_bookings_by_hour(
        self, start: dt.date, end: dt.date
    ) -> dict[int, int]:
        """Return pending and accepted bookings per starting hour."""
        rows = self.db.execute(
            text(
                """
                SELECT CAST(EXTRACT(HOUR FROM start_time) AS int), COUNT(*)
                FROM bookings
                WHERE booking_date BETWEEN :start AND :end
                  AND status IN ('PENDING', 'ACCEPTED')
                GROUP BY 1
                """
            ),
            {"start": start, "end": end},
        )
        return dict(rows.all())

    def export_rows(self, start: dt.date, end: dt.date) -> list[ExportRow]:
        """Return the bookings of the period with facility and student."""
        rows = self.db.execute(
            text(
                """
                SELECT b.id, f.name, u.first_name || ' ' || u.last_name,
                       u.email, b.booking_date, b.start_time, b.end_time,
                       b.status, b.rejection_reason, b.notes, b.created_at
                FROM bookings b
                JOIN facilities f ON f.id = b.facility_id
                JOIN users u ON u.id = b.user_id
                WHERE b.booking_date BETWEEN :start AND :end
                ORDER BY b.booking_date, b.start_time, f.name, b.id
                """
            ),
            {"start": start, "end": end},
        )
        return [ExportRow(*row) for row in rows]
