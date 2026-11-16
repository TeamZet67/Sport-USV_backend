"""Business rules for checking free and occupied slots."""

from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.repositories.availability_repository import AvailabilityRepository
from app.schemas.availability import Availability, TimeSlot
from app.services.facility_service import FacilityService

SUGGESTION_SEARCH_DAYS = 14
MAX_SUGGESTIONS = 3


def is_in_past(day: date, start: time) -> bool:
    """Check whether an interval starting at ``start`` has begun."""
    return datetime.combine(day, start) <= datetime.now()


class AvailabilityService:
    """Use cases for the availability calendar."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.repository = AvailabilityRepository(db)
        self.facilities = FacilityService(db)

    def get_availability(self, facility_id: int, day: date) -> Availability:
        """Return the slots of a day and suggestions if none is free."""
        self.facilities.get_facility(facility_id)
        slots = self._free_slots(facility_id, day)
        suggestions = []
        if not any(slot.available for slot in slots):
            suggestions = self._suggest_dates(facility_id, day)
        return Availability(
            facility_id=facility_id,
            date=day,
            slots=slots,
            suggested_dates=suggestions,
        )

    def _free_slots(self, facility_id: int, day: date) -> list[TimeSlot]:
        return [
            TimeSlot(
                start_time=row.start_time,
                end_time=row.end_time,
                available=row.available
                and not is_in_past(day, row.start_time),
            )
            for row in self.repository.find_slots(facility_id, day)
        ]

    def _suggest_dates(self, facility_id: int, day: date) -> list[date]:
        first_day = max(day, date.today())
        suggestions: list[date] = []
        for offset in range(1, SUGGESTION_SEARCH_DAYS + 1):
            candidate = first_day + timedelta(days=offset)
            slots = self._free_slots(facility_id, candidate)
            if any(slot.available for slot in slots):
                suggestions.append(candidate)
                if len(suggestions) == MAX_SUGGESTIONS:
                    break
        return suggestions
