"""REST endpoints of the administrator statistics (KAN-61)."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AdminUser
from app.schemas.error import ErrorResponse
from app.schemas.stats import OccupancyReport
from app.services.stats_service import (
    InvalidPeriodError,
    StatsService,
    resolve_period,
)

router = APIRouter(prefix="/stats", tags=["Statistics"])

ERRORS = {
    status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
    status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
}

DateFrom = Annotated[
    dt.date | None,
    Query(alias="from", description="Prima zi (implicit: acum 30 de zile)"),
]
DateTo = Annotated[
    dt.date | None,
    Query(alias="to", description="Ultima zi, inclusiv (implicit: azi)"),
]


def get_stats_service(db: Annotated[Session, Depends(get_db)]) -> StatsService:
    """Build the statistics service for the current request."""
    return StatsService(db)


Service = Annotated[StatsService, Depends(get_stats_service)]


def _period(
    date_from: dt.date | None, date_to: dt.date | None
) -> tuple[dt.date, dt.date]:
    try:
        return resolve_period(date_from, date_to)
    except InvalidPeriodError as error:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail=str(error)
        ) from error


@router.get("/occupancy", response_model=OccupancyReport, responses=ERRORS)
def occupancy(
    _admin: AdminUser,
    service: Service,
    date_from: DateFrom = None,
    date_to: DateTo = None,
) -> OccupancyReport:
    """Occupancy per facility and per starting hour (admin only).

    Booked hours count pending and accepted bookings; open hours come from
    the weekly schedule of each facility.
    """
    return service.occupancy(*_period(date_from, date_to))
