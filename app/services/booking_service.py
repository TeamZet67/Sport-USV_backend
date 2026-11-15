"""Business rules for booking requests."""

from dataclasses import dataclass
from datetime import date, time

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.user import User
from app.repositories.availability_repository import AvailabilityRepository
from app.repositories.booking_repository import BookingRepository
from app.schemas.booking import BookingCreate, BookingStatus
from app.schemas.user import UserRole
from app.services.availability_service import is_in_past
from app.services.facility_service import FacilityService

SLOT_TAKEN_MESSAGE = (
    "Intervalul ales a fost ocupat între timp. Alegeți alt interval."
)
INACTIVE_FACILITY_MESSAGE = "Facilitatea nu este disponibilă pentru rezervări."
PAST_INTERVAL_MESSAGE = "Nu se pot face rezervări pentru intervale trecute."
CLOSED_DAY_MESSAGE = "Facilitatea este închisă în ziua aleasă."
INVALID_INTERVAL_MESSAGE = (
    "Intervalul ales nu corespunde programului facilității."
)
FORBIDDEN_MESSAGE = "Nu aveți acces la această rezervare."
CANNOT_CANCEL_MESSAGE = (
    "Rezervarea nu mai poate fi anulată (a trecut sau are alt status)."
)
ACTIVE_STATUSES = frozenset(
    {BookingStatus.PENDING.value, BookingStatus.ACCEPTED.value}
)


class BookingNotFoundError(Exception):
    """Raised when a booking does not exist."""

    def __init__(self, booking_id: int) -> None:
        """Build the user-facing message for the missing booking."""
        super().__init__(f"Rezervarea cu id-ul {booking_id} nu există.")


class BookingForbiddenError(Exception):
    """Raised when a user accesses another user's booking."""


class BookingConflictError(Exception):
    """Raised when a booking conflicts with the current state."""


class InvalidBookingError(Exception):
    """Raised when a booking breaks a business rule."""


@dataclass
class BookingFilters:
    """Optional filters for listing bookings."""

    status: BookingStatus | None = None
    facility_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None


def is_admin(user: User) -> bool:
    """Check whether the user is an administrator."""
    return user.role == UserRole.ADMIN


class BookingService:
    """Use cases for students' booking requests."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.db = db
        self.repository = BookingRepository(db)
        self.availability = AvailabilityRepository(db)
        self.facilities = FacilityService(db)

    def list_bookings(
        self, user: User, filters: BookingFilters
    ) -> list[Booking]:
        """Return all bookings for admins, own bookings for students."""
        return self.repository.find_all(
            user_id=None if is_admin(user) else user.id,
            status=filters.status.value if filters.status else None,
            facility_id=filters.facility_id,
            date_from=filters.date_from,
            date_to=filters.date_to,
        )

    def get_booking(self, user: User, booking_id: int) -> Booking:
        """Return a booking visible to the user."""
        booking = self._find(booking_id)
        if not is_admin(user) and booking.user_id != user.id:
            raise BookingForbiddenError(FORBIDDEN_MESSAGE)
        return booking

    def create_booking(self, user: User, data: BookingCreate) -> Booking:
        """Create a pending booking for a free interval."""
        facility = self.facilities.get_facility(data.facility_id)
        if not facility.is_active:
            raise InvalidBookingError(INACTIVE_FACILITY_MESSAGE)
        self._check_interval(
            facility.id, data.booking_date, data.start_time, data.end_time
        )
        booking = Booking(
            user_id=user.id,
            facility_id=facility.id,
            booking_date=data.booking_date,
            start_time=data.start_time,
            end_time=data.end_time,
            status=BookingStatus.PENDING.value,
            notes=data.notes,
        )
        return self._save(booking)

    def cancel_booking(self, user: User, booking_id: int) -> None:
        """Cancel an own upcoming booking and free its interval."""
        booking = self._find(booking_id)
        if booking.user_id != user.id:
            raise BookingForbiddenError(FORBIDDEN_MESSAGE)
        if booking.status not in ACTIVE_STATUSES or is_in_past(
            booking.booking_date, booking.start_time
        ):
            raise BookingConflictError(CANNOT_CANCEL_MESSAGE)
        booking.status = BookingStatus.CANCELLED.value
        self.db.commit()

    def _find(self, booking_id: int) -> Booking:
        booking = self.repository.find_by_id(booking_id)
        if booking is None:
            raise BookingNotFoundError(booking_id)
        return booking

    def _save(self, booking: Booking) -> Booking:
        try:
            saved = self.repository.save(booking)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise BookingConflictError(SLOT_TAKEN_MESSAGE) from error
        return saved

    def _check_interval(
        self, facility_id: int, day: date, start: time, end: time
    ) -> None:
        """Require the interval to follow the facility's slots."""
        if is_in_past(day, start):
            raise InvalidBookingError(PAST_INTERVAL_MESSAGE)
        slots = self.availability.find_slots(facility_id, day)
        if not slots:
            raise InvalidBookingError(CLOSED_DAY_MESSAGE)
        starts = {slot.start_time for slot in slots}
        ends = {slot.end_time for slot in slots}
        if start not in starts or end not in ends:
            raise InvalidBookingError(INVALID_INTERVAL_MESSAGE)
