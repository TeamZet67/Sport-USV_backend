"""Data access for the ``bookings`` table."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking import Booking


class BookingRepository:
    """Read and write bookings using a SQLAlchemy session."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_by_id(self, booking_id: int) -> Booking | None:
        """Return the booking with the given id, or ``None``."""
        return self.db.get(Booking, booking_id)

    def find_all(
        self,
        user_id: int | None = None,
        status: str | None = None,
        facility_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Booking]:
        """Return bookings, newest date first, matching the filters."""
        query = select(Booking).order_by(
            Booking.booking_date.desc(), Booking.start_time.desc()
        )
        if user_id is not None:
            query = query.where(Booking.user_id == user_id)
        if status is not None:
            query = query.where(Booking.status == status)
        if facility_id is not None:
            query = query.where(Booking.facility_id == facility_id)
        if date_from is not None:
            query = query.where(Booking.booking_date >= date_from)
        if date_to is not None:
            query = query.where(Booking.booking_date <= date_to)
        return list(self.db.scalars(query))

    def save(self, booking: Booking) -> Booking:
        """Insert or update a booking; trigger errors propagate."""
        self.db.add(booking)
        self.db.flush()
        self.db.refresh(booking)
        return booking
