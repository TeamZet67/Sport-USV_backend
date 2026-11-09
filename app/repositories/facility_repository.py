"""Data access for the ``facilities`` table."""

from datetime import date
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.facility import Facility

UPCOMING_ACCEPTED_BOOKINGS_SQL = text(
    "SELECT EXISTS ("
    " SELECT 1 FROM bookings"
    " WHERE facility_id = :facility_id"
    " AND status = 'ACCEPTED'"
    " AND booking_date >= :today)"
)


class FacilityRepository:
    """Read and write facilities using a SQLAlchemy session."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_all(
        self,
        facility_type: str | None = None,
        active: bool | None = None,
    ) -> list[Facility]:
        """Return facilities ordered by id, optionally filtered."""
        query = select(Facility).order_by(Facility.id)
        if facility_type is not None:
            query = query.where(Facility.type == facility_type)
        if active is not None:
            query = query.where(Facility.is_active == active)
        return list(self.db.scalars(query))

    def find_by_id(self, facility_id: int) -> Facility | None:
        """Return the facility with the given id, or ``None``."""
        return self.db.get(Facility, facility_id)

    def create(self, values: dict[str, Any]) -> Facility:
        """Insert a new facility and return it with its generated id."""
        facility = Facility(**values)
        self.db.add(facility)
        self.db.flush()
        self.db.refresh(facility)
        return facility

    def update(self, facility: Facility, values: dict[str, Any]) -> Facility:
        """Apply new values to an existing facility."""
        for field, value in values.items():
            setattr(facility, field, value)
        self.db.flush()
        self.db.refresh(facility)
        return facility

    def delete(self, facility: Facility) -> None:
        """Delete a facility; foreign key violations propagate."""
        self.db.delete(facility)
        self.db.flush()

    def has_upcoming_accepted_bookings(
        self, facility_id: int, today: date
    ) -> bool:
        """Check for accepted bookings dated today or later."""
        result = self.db.execute(
            UPCOMING_ACCEPTED_BOOKINGS_SQL,
            {"facility_id": facility_id, "today": today},
        )
        return bool(result.scalar_one())
