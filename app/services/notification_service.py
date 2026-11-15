"""Business rules for the notifications of a user."""

from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.user import User
from app.repositories.notification_repository import NotificationRepository


class NotificationNotFoundError(Exception):
    """Raised when a notification does not exist for the user."""

    def __init__(self, notification_id: int) -> None:
        """Build the user-facing message for the missing notification."""
        super().__init__(f"Notificarea cu id-ul {notification_id} nu există.")


class NotificationService:
    """Use cases for reading notifications."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.db = db
        self.repository = NotificationRepository(db)

    def list_notifications(
        self, user: User, unread: bool | None = None
    ) -> list[Notification]:
        """Return the notifications of the user."""
        return self.repository.find_by_user(user.id, unread)

    def mark_read(
        self, user: User, notification_id: int, is_read: bool
    ) -> Notification:
        """Mark one of the user's notifications as read or unread."""
        notification = self.repository.find_by_id(notification_id)
        if notification is None or notification.user_id != user.id:
            raise NotificationNotFoundError(notification_id)
        notification.is_read = is_read
        self.db.commit()
        return notification
