"""Password hashing and JWT access tokens."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import get_settings

BCRYPT_MAX_BYTES = 72
TOKEN_TYPE = "Bearer"

# Hash checked when the email is unknown, so a failed login takes the same
# time whether or not the account exists.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode()


class InvalidTokenError(Exception):
    """Raised when an access token is missing, malformed or expired."""


@dataclass(frozen=True)
class TokenPayload:
    """Claims read from a valid access token."""

    user_id: int
    role: str


def hash_password(password: str) -> str:
    """Return the bcrypt hash of a password."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password against a stored bcrypt hash.

    With no stored hash the check still runs against a dummy hash and
    fails, which keeps the response time independent of the account.
    """
    encoded = password.encode()
    if len(encoded) > BCRYPT_MAX_BYTES:
        return False
    try:
        matches = bcrypt.checkpw(
            encoded, (password_hash or _DUMMY_HASH).encode()
        )
    except ValueError:
        return False
    return matches and password_hash is not None


def access_token_lifetime_seconds() -> int:
    """Return how long an access token is valid, in seconds."""
    return get_settings().access_token_expire_minutes * 60


def create_access_token(user_id: int, role: str) -> str:
    """Create a signed JWT for the given user."""
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(seconds=access_token_lifetime_seconds()),
    }
    return jwt.encode(
        claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> TokenPayload:
    """Validate a JWT and return its claims.

    Raises ``InvalidTokenError`` if the signature, expiry or claims are
    not valid.
    """
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
        return TokenPayload(user_id=int(claims["sub"]), role=claims["role"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as error:
        raise InvalidTokenError from error
