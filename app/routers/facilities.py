"""REST endpoints for the facility catalogue."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_admin
from app.models.facility import Facility as FacilityModel
from app.schemas.error import ErrorResponse
from app.schemas.facility import Facility, FacilityInput, FacilityType
from app.services.facility_service import (
    FacilityConflictError,
    FacilityNotFoundError,
    FacilityService,
)

router = APIRouter(prefix="/facilities", tags=["Facilities"])

NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}}
BAD_REQUEST = {status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse}}
CONFLICT = {status.HTTP_409_CONFLICT: {"model": ErrorResponse}}
ADMIN_ONLY = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
    status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
}
ADMIN_DEPENDENCIES = [Depends(require_admin)]

FacilityId = Annotated[int, Path(alias="facilityId")]


def get_facility_service(
    db: Annotated[Session, Depends(get_db)],
) -> FacilityService:
    """Build the facility service for the current request."""
    return FacilityService(db)


Service = Annotated[FacilityService, Depends(get_facility_service)]


def _not_found(error: FacilityNotFoundError) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error))


@router.get("", response_model=list[Facility], responses=BAD_REQUEST)
def list_facilities(
    service: Service,
    facility_type: Annotated[FacilityType | None, Query(alias="type")] = None,
    active: bool | None = None,
) -> list[FacilityModel]:
    """List facilities, optionally filtered by type and status."""
    return service.list_facilities(facility_type, active)


@router.get("/{facilityId}", response_model=Facility, responses=NOT_FOUND)
def get_facility(facility_id: FacilityId, service: Service) -> FacilityModel:
    """Return a single facility."""
    try:
        return service.get_facility(facility_id)
    except FacilityNotFoundError as error:
        raise _not_found(error) from error


@router.post(
    "",
    response_model=Facility,
    status_code=status.HTTP_201_CREATED,
    responses={**BAD_REQUEST, **ADMIN_ONLY},
    dependencies=ADMIN_DEPENDENCIES,
)
def create_facility(data: FacilityInput, service: Service) -> FacilityModel:
    """Create a new facility."""
    return service.create_facility(data)


@router.put(
    "/{facilityId}",
    response_model=Facility,
    responses={**BAD_REQUEST, **NOT_FOUND, **ADMIN_ONLY},
    dependencies=ADMIN_DEPENDENCIES,
)
def update_facility(
    facility_id: FacilityId, data: FacilityInput, service: Service
) -> FacilityModel:
    """Replace the data of an existing facility."""
    try:
        return service.update_facility(facility_id, data)
    except FacilityNotFoundError as error:
        raise _not_found(error) from error


@router.delete(
    "/{facilityId}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**NOT_FOUND, **CONFLICT, **ADMIN_ONLY},
    dependencies=ADMIN_DEPENDENCIES,
)
def delete_facility(facility_id: FacilityId, service: Service) -> None:
    """Delete a facility that has no bookings."""
    try:
        service.delete_facility(facility_id)
    except FacilityNotFoundError as error:
        raise _not_found(error) from error
    except FacilityConflictError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
