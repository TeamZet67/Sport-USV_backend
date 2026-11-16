"""Request and response schemas for notifications."""

from datetime import datetime
from enum import StrEnum

from app.schemas.base import CamelModel


class NotificationType(StrEnum):
    """Events a user is notified about."""

    BOOKING_ACCEPTED = "BOOKING_ACCEPTED"
    BOOKING_REJECTED = "BOOKING_REJECTED"
    BOOKING_MODIFIED = "BOOKING_MODIFIED"
    BOOKING_CANCELLED = "BOOKING_CANCELLED"


class NotificationUpdate(CamelModel):
    """Payload for marking a notification as read or unread."""

    is_read: bool


class Notification(CamelModel):
    """Notification returned by the API."""

    id: int
    user_id: int
    booking_id: int | None
    type: NotificationType
    message: str
    is_read: bool
    sent_at: datetime
