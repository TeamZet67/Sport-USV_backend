"""Administrator statistics: occupancy report and CSV export."""

import csv
import datetime as dt
import io

from sqlalchemy.orm import Session

from app.repositories.stats_repository import StatsRepository
from app.schemas.stats import (
    FacilityOccupancy,
    HourBucket,
    OccupancyReport,
    StatusCounts,
)

MAX_PERIOD_DAYS = 366
DEFAULT_PERIOD_DAYS = 30
# Bookings that occupy their slot.
ACTIVE_STATUSES = ("PENDING", "ACCEPTED")
STATUS_LABELS = {
    "PENDING": "În așteptare",
    "ACCEPTED": "Acceptată",
    "REJECTED": "Respinsă",
    "CANCELLED": "Anulată",
}
CSV_HEADER = (
    "ID",
    "Facilitate",
    "Student",
    "Email",
    "Data",
    "Ora început",
    "Ora sfârșit",
    "Status",
    "Motivul respingerii",
    "Observații",
    "Creată la",
)
# A cell starting with one of these runs as a formula in Excel.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class InvalidPeriodError(Exception):
    """Raised when the requested period is empty or too long."""


def resolve_period(
    date_from: dt.date | None,
    date_to: dt.date | None,
    today: dt.date | None = None,
) -> tuple[dt.date, dt.date]:
    """Fill in a missing bound and validate the period.

    With no bounds the period is the last 30 days, ending today.
    """
    end = date_to or (
        date_from + dt.timedelta(days=DEFAULT_PERIOD_DAYS - 1)
        if date_from
        else today or dt.date.today()
    )
    start = date_from or end - dt.timedelta(days=DEFAULT_PERIOD_DAYS - 1)
    if end < start:
        raise InvalidPeriodError(
            "Data de sfârșit trebuie să fie după data de început."
        )
    if (end - start).days + 1 > MAX_PERIOD_DAYS:
        raise InvalidPeriodError(
            f"Perioada poate avea cel mult {MAX_PERIOD_DAYS} de zile."
        )
    return start, end


def _percent(part: float, whole: float) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def _neutralise(value: object) -> str:
    """Return a CSV cell that Excel will not run as a formula."""
    cell = "" if value is None else str(value)
    return f"'{cell}" if cell.startswith(FORMULA_PREFIXES) else cell


class StatsService:
    """Use cases of the administrator statistics."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.repository = StatsRepository(db)

    def occupancy(self, start: dt.date, end: dt.date) -> OccupancyReport:
        """Build the occupancy report of the period."""
        open_hours = self.repository.open_hours(start, end)
        totals = self.repository.status_totals(start, end)
        by_facility: dict[int, StatusCounts] = {}
        booked: dict[int, float] = {}
        for row in totals:
            counts = by_facility.setdefault(row.facility_id, StatusCounts())
            setattr(counts, row.status.lower(), row.count)
            if row.status in ACTIVE_STATUSES:
                booked[row.facility_id] = (
                    booked.get(row.facility_id, 0.0) + row.hours
                )

        facilities = [
            FacilityOccupancy(
                facility_id=facility.id,
                facility_name=facility.name,
                facility_type=facility.type,
                is_active=facility.is_active,
                open_hours=round(open_hours.get(facility.id, 0.0), 2),
                booked_hours=round(booked.get(facility.id, 0.0), 2),
                occupancy_percent=_percent(
                    booked.get(facility.id, 0.0),
                    open_hours.get(facility.id, 0.0),
                ),
                bookings=by_facility.get(facility.id, StatusCounts()),
            )
            for facility in self.repository.facilities()
            if facility.is_active or facility.id in by_facility
        ]
        hours = self.repository.active_bookings_by_hour(start, end)
        total_open = sum(f.open_hours for f in facilities)
        total_booked = sum(f.booked_hours for f in facilities)
        return OccupancyReport(
            date_from=start,
            date_to=end,
            open_hours=round(total_open, 2),
            booked_hours=round(total_booked, 2),
            occupancy_percent=_percent(total_booked, total_open),
            bookings=StatusCounts(
                **{
                    status.lower(): sum(
                        r.count for r in totals if r.status == status
                    )
                    for status in STATUS_LABELS
                }
            ),
            facilities=facilities,
            by_hour=[
                HourBucket(hour=hour, bookings=hours.get(hour, 0))
                for hour in range(24)
            ],
        )

    def bookings_csv(self, start: dt.date, end: dt.date) -> str:
        """Return the bookings of the period as CSV for Excel.

        UTF-8 with a byte order mark and ``;`` as separator, so Excel opens
        it with Romanian characters and columns in place.
        """
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
        writer.writerow(CSV_HEADER)
        for row in self.repository.export_rows(start, end):
            writer.writerow(
                [
                    row.id,
                    _neutralise(row.facility),
                    _neutralise(row.student),
                    _neutralise(row.email),
                    row.booking_date.isoformat(),
                    row.start_time.strftime("%H:%M"),
                    row.end_time.strftime("%H:%M"),
                    STATUS_LABELS.get(row.status, row.status),
                    _neutralise(row.rejection_reason),
                    _neutralise(row.notes),
                    row.created_at.strftime("%Y-%m-%d %H:%M"),
                ]
            )
        return "﻿" + buffer.getvalue()
