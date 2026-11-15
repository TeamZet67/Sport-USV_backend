"""Business rules for the weekly schedule of a facility."""

from sqlalchemy.orm import Session

from app.models.schedule import FacilitySchedule
from app.repositories.schedule_repository import ScheduleRepository
from app.schemas.schedule import ScheduleInput
from app.services.facility_service import FacilityService

DUPLICATE_DAY_MESSAGE = "Fiecare zi poate apărea o singură dată în program."


class InvalidScheduleError(Exception):
    """Raised when a schedule breaks a business rule."""


class ScheduleService:
    """Use cases for reading and changing opening hours."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.db = db
        self.repository = ScheduleRepository(db)
        self.facilities = FacilityService(db)

    def list_schedules(self, facility_id: int) -> list[FacilitySchedule]:
        """Return the schedule of an existing facility."""
        self.facilities.get_facility(facility_id)
        return self.repository.find_by_facility(facility_id)

    def replace_schedules(
        self, facility_id: int, items: list[ScheduleInput]
    ) -> list[FacilitySchedule]:
        """Replace the whole weekly schedule of a facility."""
        self.facilities.get_facility(facility_id)
        days = [item.day_of_week for item in items]
        if len(days) != len(set(days)):
            raise InvalidScheduleError(DUPLICATE_DAY_MESSAGE)
        schedules = self.repository.replace(
            facility_id, [item.model_dump() for item in items]
        )
        self.db.commit()
        return schedules
