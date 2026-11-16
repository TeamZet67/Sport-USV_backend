"""Response schemas for the availability calendar."""

import datetime as dt

from app.schemas.base import CamelModel
from app.schemas.types import ClockTime


class TimeSlot(CamelModel):
    """A bookable interval of a day."""

    start_time: ClockTime
    end_time: ClockTime
    available: bool


class Availability(CamelModel):
    """The slots of a facility for one day.

    ``suggested_dates`` lists the next days with free slots when the
    requested day has none.
    """

    facility_id: int
    date: dt.date
    slots: list[TimeSlot]
    suggested_dates: list[dt.date] = []
