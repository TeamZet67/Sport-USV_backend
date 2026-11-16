"""Request and response schemas for accounts and authentication."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import Field, StringConstraints, field_validator

from app.schemas.base import CamelModel
from app.security import BCRYPT_MAX_BYTES, TOKEN_TYPE

USV_EMAIL_PATTERN = r"(?i)^[A-Za-z0-9._%+-]+@(student\.)?usv\.ro$"
PASSWORD_MIN_LENGTH = 8

UsvEmail = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=255,
        pattern=USV_EMAIL_PATTERN,
    ),
]
PersonName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
]


class UserRole(StrEnum):
    """Roles a user can have."""

    STUDENT = "STUDENT"
    ADMIN = "ADMIN"


class User(CamelModel):
    """Account data returned by the API (never includes the password)."""

    id: int
    email: str
    first_name: str
    last_name: str
    phone: str | None = None
    role: UserRole
    created_at: datetime


class RegisterRequest(CamelModel):
    """Payload for creating a student account with a USV email."""

    email: UsvEmail
    password: Annotated[str, Field(min_length=PASSWORD_MIN_LENGTH)]
    first_name: PersonName
    last_name: PersonName
    phone: Annotated[
        str | None,
        StringConstraints(strip_whitespace=True, max_length=20),
    ] = None

    @field_validator("password")
    @classmethod
    def _password_fits_bcrypt(cls, password: str) -> str:
        if len(password.encode()) > BCRYPT_MAX_BYTES:
            raise ValueError(
                f"poate avea cel mult {BCRYPT_MAX_BYTES} de octeți"
            )
        return password

    @field_validator("phone")
    @classmethod
    def _empty_phone_is_none(cls, phone: str | None) -> str | None:
        return phone or None


class LoginRequest(CamelModel):
    """Credentials sent to obtain an access token."""

    email: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_lower=True, min_length=1),
    ]
    password: Annotated[str, Field(min_length=1)]


class AuthResponse(CamelModel):
    """Result of a successful login.

    The JWT itself is not in the body: it is set as an HttpOnly cookie so
    that scripts in the browser cannot read it.
    """

    token_type: str = TOKEN_TYPE
    expires_in: int
    user: User
