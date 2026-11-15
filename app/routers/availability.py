"""REST endpoint for the availability calendar of a facility."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.facilities import BAD_REQUEST, NOT_FOUND, FacilityId
from app.schemas.availability import Availability
from app.services.availability_service import AvailabilityService
from app.services.facility_service import FacilityNotFoundError

router = APIRouter(prefix="/facilities", tags=["Availability"])


def get_availability_service(
    db: Annotated[Session, Depends(get_db)],
) -> AvailabilityService:
    """Build the availability service for the current request."""
    return AvailabilityService(db)


Service = Annotated[AvailabilityService, Depends(get_availability_service)]


@router.get(
    "/{facilityId}/availability",
    response_model=Availability,
    responses={**BAD_REQUEST, **NOT_FOUND},
)
def get_availability(
    facility_id: FacilityId,
    day: Annotated[date, Query(alias="date")],
    service: Service,
) -> Availability:
    """Return the free and occupied slots of a facility for one day."""
    try:
        return service.get_availability(facility_id, day)
    except FacilityNotFoundError as error:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
