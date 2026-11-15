"""REST endpoints for the authenticated user's notifications."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import CurrentUser
from app.models.notification import Notification as NotificationModel
from app.schemas.error import ErrorResponse
from app.schemas.notification import Notification, NotificationUpdate
from app.services.notification_service import (
    NotificationNotFoundError,
    NotificationService,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])

UNAUTHORIZED = {status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}}
NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}}

NotificationId = Annotated[int, Path(alias="notificationId")]


def get_notification_service(
    db: Annotated[Session, Depends(get_db)],
) -> NotificationService:
    """Build the notification service for the current request."""
    return NotificationService(db)


Service = Annotated[NotificationService, Depends(get_notification_service)]


@router.get("", response_model=list[Notification], responses=UNAUTHORIZED)
def list_notifications(
    user: CurrentUser, service: Service, unread: bool | None = None
) -> list[NotificationModel]:
    """List the notifications of the authenticated user."""
    return service.list_notifications(user, unread)


@router.put(
    "/{notificationId}",
    response_model=Notification,
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def update_notification(
    notification_id: NotificationId,
    data: NotificationUpdate,
    user: CurrentUser,
    service: Service,
) -> NotificationModel:
    """Mark a notification as read or unread."""
    try:
        return service.mark_read(user, notification_id, data.is_read)
    except NotificationNotFoundError as error:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error
