"""Helpers that insert test data inside the rolled-back transaction."""

from datetime import date, time, timedelta

from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.models.schedule import FacilitySchedule

ALL_DAYS = range(1, 8)


def create_facility(
    db_session: Session, days: range = ALL_DAYS, is_active: bool = True
) -> Facility:
    """Insert a facility with 60-minute slots, open 08:00-12:00."""
    facility = Facility(
        name="Teren pytest",
        type="SPORTS_FIELD",
        capacity=10,
        slot_duration_minutes=60,
        is_active=is_active,
    )
    db_session.add(facility)
    db_session.flush()
    db_session.add_all(
        FacilitySchedule(
            facility_id=facility.id,
            day_of_week=day,
            open_time=time(8),
            close_time=time(12),
        )
        for day in days
    )
    db_session.flush()
    return facility


def future_monday(weeks_ahead: int = 8) -> date:
    """Return a Monday safely in the future."""
    today = date.today()
    return today + timedelta(days=7 * weeks_ahead - today.weekday())
