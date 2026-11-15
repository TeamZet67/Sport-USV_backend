"""Data access for the ``notifications`` table."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification import Notification


class NotificationRepository:
    """Read and update notifications using a SQLAlchemy session."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_by_user(
        self, user_id: int, unread: bool | None = None
    ) -> list[Notification]:
        """Return a user's notifications, newest first."""
        query = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.sent_at.desc(), Notification.id.desc())
        )
        if unread is not None:
            query = query.where(Notification.is_read == (not unread))
        return list(self.db.scalars(query))

    def find_by_id(self, notification_id: int) -> Notification | None:
        """Return the notification with the given id, or ``None``."""
        return self.db.get(Notification, notification_id)
