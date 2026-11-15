"""REST endpoints for the weekly schedule of a facility."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AdminUser
from app.models.schedule import FacilitySchedule
from app.routers.facilities import (
    ADMIN_ONLY,
    BAD_REQUEST,
    NOT_FOUND,
    FacilityId,
)
from app.schemas.schedule import Schedule, ScheduleInput
from app.services.facility_service import FacilityNotFoundError
from app.services.schedule_service import (
    InvalidScheduleError,
    ScheduleService,
)

router = APIRouter(prefix="/facilities", tags=["Facilities"])


def get_schedule_service(
    db: Annotated[Session, Depends(get_db)],
) -> ScheduleService:
    """Build the schedule service for the current request."""
    return ScheduleService(db)


Service = Annotated[ScheduleService, Depends(get_schedule_service)]


@router.get(
    "/{facilityId}/schedules",
    response_model=list[Schedule],
    responses=NOT_FOUND,
)
def list_schedules(
    facility_id: FacilityId, service: Service
) -> list[FacilitySchedule]:
    """Return the weekly schedule of a facility."""
    try:
        return service.list_schedules(facility_id)
    except FacilityNotFoundError as error:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error


@router.put(
    "/{facilityId}/schedules",
    response_model=list[Schedule],
    responses={**BAD_REQUEST, **NOT_FOUND, **ADMIN_ONLY},
)
def replace_schedules(
    facility_id: FacilityId,
    items: list[ScheduleInput],
    service: Service,
    _admin: AdminUser,
) -> list[FacilitySchedule]:
    """Replace the weekly schedule of a facility."""
    try:
        return service.replace_schedules(facility_id, items)
    except FacilityNotFoundError as error:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
    except InvalidScheduleError as error:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail=str(error)
        ) from error
