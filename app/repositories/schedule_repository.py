"""Data access for the ``facility_schedules`` table."""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.schedule import FacilitySchedule


class ScheduleRepository:
    """Read and replace the weekly schedule of a facility."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_by_facility(self, facility_id: int) -> list[FacilitySchedule]:
        """Return the schedule of a facility ordered by day."""
        query = (
            select(FacilitySchedule)
            .where(FacilitySchedule.facility_id == facility_id)
            .order_by(FacilitySchedule.day_of_week)
        )
        return list(self.db.scalars(query))

    def replace(
        self, facility_id: int, items: list[dict[str, Any]]
    ) -> list[FacilitySchedule]:
        """Delete the current schedule and insert the given days."""
        self.db.execute(
            delete(FacilitySchedule).where(
                FacilitySchedule.facility_id == facility_id
            )
        )
        self.db.add_all(
            FacilitySchedule(facility_id=facility_id, **item) for item in items
        )
        self.db.flush()
        return self.find_by_facility(facility_id)
