"""Data access for the ``fn_get_availability`` database function."""

from datetime import date

from sqlalchemy import Row, text
from sqlalchemy.orm import Session

AVAILABILITY_SQL = text(
    "SELECT start_time, end_time, available"
    " FROM fn_get_availability(:facility_id, :day)"
)


class AvailabilityRepository:
    """Read the slots of a facility computed by the database."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_slots(self, facility_id: int, day: date) -> list[Row]:
        """Return the slots of a day; empty when the facility is closed."""
        result = self.db.execute(
            AVAILABILITY_SQL, {"facility_id": facility_id, "day": day}
        )
        return list(result)
