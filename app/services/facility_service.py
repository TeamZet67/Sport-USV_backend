"""Business rules for managing facilities."""

from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.repositories.facility_repository import FacilityRepository
from app.schemas.facility import FacilityInput, FacilityType

UPCOMING_BOOKINGS_MESSAGE = (
    "Facilitatea are rezervări viitoare acceptate și nu poate fi ștearsă; "
    "dezactivați-o."
)
HAS_BOOKINGS_MESSAGE = (
    "Facilitatea are rezervări și nu poate fi ștearsă; dezactivați-o."
)


class FacilityNotFoundError(Exception):
    """Raised when a facility does not exist."""

    def __init__(self, facility_id: int) -> None:
        """Build the user-facing message for the missing facility."""
        super().__init__(f"Facilitatea cu id-ul {facility_id} nu există.")
        self.facility_id = facility_id


class FacilityConflictError(Exception):
    """Raised when an operation conflicts with existing bookings."""


class FacilityService:
    """Use cases for the facility catalogue."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.db = db
        self.repository = FacilityRepository(db)

    def list_facilities(
        self,
        facility_type: FacilityType | None = None,
        active: bool | None = None,
    ) -> list[Facility]:
        """Return the facilities that match the optional filters."""
        type_value = facility_type.value if facility_type else None
        return self.repository.find_all(type_value, active)

    def get_facility(self, facility_id: int) -> Facility:
        """Return a facility or raise ``FacilityNotFoundError``."""
        facility = self.repository.find_by_id(facility_id)
        if facility is None:
            raise FacilityNotFoundError(facility_id)
        return facility

    def create_facility(self, data: FacilityInput) -> Facility:
        """Create a facility from validated input."""
        facility = self.repository.create(data.model_dump(mode="json"))
        self.db.commit()
        return facility

    def update_facility(
        self, facility_id: int, data: FacilityInput
    ) -> Facility:
        """Replace all editable fields of an existing facility."""
        facility = self.get_facility(facility_id)
        updated = self.repository.update(
            facility, data.model_dump(mode="json")
        )
        self.db.commit()
        return updated

    def delete_facility(
        self, facility_id: int, today: date | None = None
    ) -> None:
        """Delete a facility that has no bookings.

        Facilities with accepted bookings from ``today`` onwards are
        rejected up front. Any other booking still blocks the deletion
        through the ``ON DELETE RESTRICT`` foreign key, which is reported
        as a conflict as well.
        """
        facility = self.get_facility(facility_id)
        check_date = today or date.today()
        if self.repository.has_upcoming_accepted_bookings(
            facility_id, check_date
        ):
            raise FacilityConflictError(UPCOMING_BOOKINGS_MESSAGE)
        try:
            self.repository.delete(facility)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise FacilityConflictError(HAS_BOOKINGS_MESSAGE) from error
