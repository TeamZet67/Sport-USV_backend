"""Request and response schemas for bookings."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.base import CamelModel
from app.schemas.types import ClockTime

Notes = Annotated[str | None, Field(max_length=500)]


class BookingStatus(StrEnum):
    """Lifecycle states of a booking."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class ReviewDecision(StrEnum):
    """Statuses an administrator can give to a pending booking."""

    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class BookingUpdate(CamelModel):
    """Payload for moving a booking to another date or interval."""

    booking_date: date
    start_time: ClockTime
    end_time: ClockTime
    notes: Notes = None

    @model_validator(mode="after")
    def check_interval(self) -> Self:
        """Require the interval to end after it starts."""
        if self.end_time <= self.start_time:
            raise PydanticCustomError(
                "end_before_start",
                "ora de sfârșit trebuie să fie după ora de început",
            )
        return self


class BookingCreate(BookingUpdate):
    """Payload for requesting a booking."""

    facility_id: int


class BookingStatusUpdate(CamelModel):
    """Payload for accepting or rejecting a pending booking."""

    status: ReviewDecision
    rejection_reason: Annotated[
        str | None, StringConstraints(strip_whitespace=True)
    ] = None

    @model_validator(mode="after")
    def check_reason(self) -> Self:
        """Require a reason when the booking is rejected."""
        rejected = self.status == ReviewDecision.REJECTED
        if rejected and not self.rejection_reason:
            raise PydanticCustomError(
                "reason_required",
                "motivul respingerii este obligatoriu",
            )
        return self


class Booking(CamelModel):
    """Booking returned by the API."""

    id: int
    user_id: int
    student_name: str
    student_email: str
    facility_id: int
    facility_name: str
    booking_date: date
    start_time: ClockTime
    end_time: ClockTime
    status: BookingStatus
    notes: str | None
    rejection_reason: str | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
