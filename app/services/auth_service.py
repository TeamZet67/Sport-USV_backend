"""Business rules for creating accounts and logging in."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import LoginRequest, RegisterRequest, UserRole
from app.security import (
    access_token_lifetime_seconds,
    create_access_token,
    hash_password,
    verify_password,
)

EMAIL_TAKEN_MESSAGE = "Există deja un cont cu această adresă de email."
INVALID_CREDENTIALS_MESSAGE = "Email sau parolă incorectă."


class EmailAlreadyRegisteredError(Exception):
    """Raised when an account with the same email already exists."""

    def __init__(self) -> None:
        """Build the user-facing message."""
        super().__init__(EMAIL_TAKEN_MESSAGE)


class InvalidCredentialsError(Exception):
    """Raised when the email or the password is wrong."""

    def __init__(self) -> None:
        """Build the user-facing message."""
        super().__init__(INVALID_CREDENTIALS_MESSAGE)


class AuthService:
    """Use cases for accounts and authentication."""

    def __init__(self, db: Session) -> None:
        """Create the service on top of a database session."""
        self.db = db
        self.repository = UserRepository(db)

    def register(self, data: RegisterRequest) -> User:
        """Create a student account; the password is stored as a hash."""
        if self.repository.find_by_email(data.email) is not None:
            raise EmailAlreadyRegisteredError
        try:
            user = self.repository.create(
                {
                    "email": data.email,
                    "password_hash": hash_password(data.password),
                    "first_name": data.first_name,
                    "last_name": data.last_name,
                    "phone": data.phone,
                    "role": UserRole.STUDENT.value,
                }
            )
            self.db.commit()
        except IntegrityError as error:
            # Two registrations with the same email raced each other.
            self.db.rollback()
            raise EmailAlreadyRegisteredError from error
        return user

    def login(self, data: LoginRequest) -> tuple[str, int, User]:
        """Check the credentials and issue an access token.

        Returns the token, its lifetime in seconds and the user.
        """
        user = self.repository.find_by_email(data.email)
        password_hash = user.password_hash if user else None
        if not verify_password(data.password, password_hash) or not user:
            raise InvalidCredentialsError
        token = create_access_token(user.id, user.role)
        return token, access_token_lifetime_seconds(), user
