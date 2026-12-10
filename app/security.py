"""Password hashing and JWT access tokens."""

import threading
import time
import uuid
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
    token_id: str | None = None
    expires_at: int | None = None


class RevokedTokens:
    """Ids (``jti``) of tokens revoked at logout, kept until they expire.

    The list lives in memory, so it is per process and is emptied on
    restart; it fits the single-instance deployment of the application.
    """

    def __init__(self) -> None:
        """Start with no revoked tokens."""
        self._expiry_by_id: dict[str, int] = {}
        self._lock = threading.Lock()

    def revoke(self, token_id: str, expires_at: int) -> None:
        """Reject the token with this id until ``expires_at`` (Unix time)."""
        with self._lock:
            now = int(time.time())
            self._expiry_by_id = {
                jti: exp
                for jti, exp in self._expiry_by_id.items()
                if exp > now
            }
            self._expiry_by_id[token_id] = expires_at

    def is_revoked(self, token_id: str | None) -> bool:
        """Return whether the token with this id was revoked."""
        if token_id is None:
            return False
        with self._lock:
            return token_id in self._expiry_by_id

    def clear(self) -> None:
        """Forget every revoked token."""
        with self._lock:
            self._expiry_by_id.clear()


revoked_tokens = RevokedTokens()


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
        "jti": uuid.uuid4().hex,
        "exp": now + timedelta(seconds=access_token_lifetime_seconds()),
    }
    return jwt.encode(
        claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> TokenPayload:
    """Validate a JWT and return its claims.

    Raises ``InvalidTokenError`` if the signature, expiry or claims are
    not valid, or if the token was revoked at logout.
    """
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
        payload = TokenPayload(
            user_id=int(claims["sub"]),
            role=claims["role"],
            token_id=claims.get("jti"),
            expires_at=int(claims["exp"]),
        )
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as error:
        raise InvalidTokenError from error
    if revoked_tokens.is_revoked(payload.token_id):
        raise InvalidTokenError
    return payload


def revoke_access_token(token: str) -> None:
    """Revoke a valid token until it expires; ignore an invalid one."""
    try:
        payload = decode_access_token(token)
    except InvalidTokenError:
        return
    if payload.token_id is not None and payload.expires_at is not None:
        revoked_tokens.revoke(payload.token_id, payload.expires_at)
