"""ORM model for the ``facility_schedules`` table."""

from datetime import time

from sqlalchemy import ForeignKey, Integer, SmallInteger, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class FacilitySchedule(Base):
    """Opening hours of a facility for one day of the week."""

    __tablename__ = "facility_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id"))
    day_of_week: Mapped[int] = mapped_column(SmallInteger)
    open_time: Mapped[time] = mapped_column(Time)
    close_time: Mapped[time] = mapped_column(Time)
