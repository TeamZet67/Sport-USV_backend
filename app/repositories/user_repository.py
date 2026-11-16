"""Data access for the ``users`` table."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Read and write users using a SQLAlchemy session."""

    def __init__(self, db: Session) -> None:
        """Store the session used for all queries."""
        self.db = db

    def find_by_id(self, user_id: int) -> User | None:
        """Return the user with the given id, or ``None``."""
        return self.db.get(User, user_id)

    def find_by_email(self, email: str) -> User | None:
        """Return the user with the given email (case-insensitive)."""
        query = select(User).where(func.lower(User.email) == email.lower())
        return self.db.scalar(query)

    def create(self, values: dict[str, Any]) -> User:
        """Insert a new user and return it with its generated fields."""
        user = User(**values)
        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)
        return user
