"""Schemas of the administrator statistics (KAN-61)."""

import datetime as dt

from app.schemas.base import CamelModel
from app.schemas.facility import FacilityType


class StatusCounts(CamelModel):
    """Number of bookings per status."""

    pending: int = 0
    accepted: int = 0
    rejected: int = 0
    cancelled: int = 0


class FacilityOccupancy(CamelModel):
    """Occupancy of one facility in the period."""

    facility_id: int
    facility_name: str
    facility_type: FacilityType
    is_active: bool
    open_hours: float
    booked_hours: float
    occupancy_percent: float
    bookings: StatusCounts


class HourBucket(CamelModel):
    """Pending and accepted bookings that start in one hour of the day."""

    hour: int
    bookings: int


class OccupancyReport(CamelModel):
    """Occupancy per facility and per hour for a period."""

    date_from: dt.date
    date_to: dt.date
    open_hours: float
    booked_hours: float
    occupancy_percent: float
    bookings: StatusCounts
    facilities: list[FacilityOccupancy]
    by_hour: list[HourBucket]
