"""REST endpoints for booking requests."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AdminUser, CurrentUser
from app.models.booking import Booking as BookingModel
from app.schemas.booking import (
    Booking,
    BookingCreate,
    BookingStatus,
    BookingStatusUpdate,
    BookingUpdate,
)
from app.schemas.error import ErrorResponse
from app.services.booking_service import (
    BookingConflictError,
    BookingFilters,
    BookingForbiddenError,
    BookingNotFoundError,
    BookingService,
    InvalidBookingError,
)
from app.services.facility_service import FacilityNotFoundError

router = APIRouter(prefix="/bookings", tags=["Bookings"])

ERRORS = {
    code: {"model": ErrorResponse}
    for code in (
        status.HTTP_400_BAD_REQUEST,
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
        status.HTTP_404_NOT_FOUND,
        status.HTTP_409_CONFLICT,
    )
}
ERROR_STATUS = {
    BookingNotFoundError: status.HTTP_404_NOT_FOUND,
    FacilityNotFoundError: status.HTTP_404_NOT_FOUND,
    BookingForbiddenError: status.HTTP_403_FORBIDDEN,
    BookingConflictError: status.HTTP_409_CONFLICT,
    InvalidBookingError: status.HTTP_400_BAD_REQUEST,
}
BOOKING_ERRORS = tuple(ERROR_STATUS)

BookingId = Annotated[int, Path(alias="bookingId")]


def get_booking_service(
    db: Annotated[Session, Depends(get_db)],
) -> BookingService:
    """Build the booking service for the current request."""
    return BookingService(db)


Service = Annotated[BookingService, Depends(get_booking_service)]


def _http_error(error: Exception) -> HTTPException:
    return HTTPException(ERROR_STATUS[type(error)], detail=str(error))


@router.get("", response_model=list[Booking], responses=ERRORS)
def list_bookings(
    user: CurrentUser,
    service: Service,
    booking_status: Annotated[
        BookingStatus | None, Query(alias="status")
    ] = None,
    facility_id: Annotated[int | None, Query(alias="facilityId")] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
) -> list[BookingModel]:
    """List own bookings (students) or all bookings (admins)."""
    filters = BookingFilters(booking_status, facility_id, date_from, date_to)
    return service.list_bookings(user, filters)


@router.post(
    "",
    response_model=Booking,
    status_code=status.HTTP_201_CREATED,
    responses=ERRORS,
)
def create_booking(
    data: BookingCreate, user: CurrentUser, service: Service
) -> BookingModel:
    """Send a booking request; it starts as ``PENDING``."""
    try:
        return service.create_booking(user, data)
    except BOOKING_ERRORS as error:
        raise _http_error(error) from error


@router.get("/{bookingId}", response_model=Booking, responses=ERRORS)
def get_booking(
    booking_id: BookingId, user: CurrentUser, service: Service
) -> BookingModel:
    """Return a single booking."""
    try:
        return service.get_booking(user, booking_id)
    except BOOKING_ERRORS as error:
        raise _http_error(error) from error


@router.delete(
    "/{bookingId}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS
)
def cancel_booking(
    booking_id: BookingId, user: CurrentUser, service: Service
) -> None:
    """Cancel an own booking; its status becomes ``CANCELLED``."""
    try:
        service.cancel_booking(user, booking_id)
    except BOOKING_ERRORS as error:
        raise _http_error(error) from error


@router.put("/{bookingId}", response_model=Booking, responses=ERRORS)
def update_booking(
    booking_id: BookingId,
    data: BookingUpdate,
    service: Service,
    _admin: AdminUser,
) -> BookingModel:
    """Move a booking to another date or interval (administrators)."""
    try:
        return service.update_booking(booking_id, data)
    except BOOKING_ERRORS as error:
        raise _http_error(error) from error


@router.put("/{bookingId}/status", response_model=Booking, responses=ERRORS)
def review_booking(
    booking_id: BookingId,
    data: BookingStatusUpdate,
    service: Service,
    admin: AdminUser,
) -> BookingModel:
    """Accept or reject a pending booking (administrators)."""
    try:
        return service.review_booking(admin, booking_id, data)
    except BOOKING_ERRORS as error:
        raise _http_error(error) from error
