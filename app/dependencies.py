"""Request dependencies that authenticate the caller and check roles."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserRole
from app.security import TOKEN_TYPE, InvalidTokenError, decode_access_token

NOT_AUTHENTICATED_MESSAGE = "Autentificare necesară."
INVALID_TOKEN_MESSAGE = (
    "Sesiunea a expirat sau token-ul este invalid. Autentificați-vă din nou."
)
FORBIDDEN_MESSAGE = "Nu aveți drepturi pentru această operație."

# auto_error=False so missing credentials return 401 in our error format
# instead of FastAPI's default 403.
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": TOKEN_TYPE},
    )


def get_request_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> str | None:
    """Return the access token sent with the request, if any.

    The browser frontend sends the token in an HttpOnly cookie; other API
    clients (Swagger UI, tests, scripts) may use ``Authorization: Bearer``.
    """
    if credentials is not None:
        return credentials.credentials
    return request.cookies.get(get_settings().auth_cookie_name)


RequestToken = Annotated[str | None, Depends(get_request_token)]


def get_current_user(
    token: RequestToken,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Return the user identified by the access token.

    The user is loaded from the database on every request, so deleted
    accounts and role changes take effect immediately.
    """
    if not token:
        raise _unauthorized(NOT_AUTHENTICATED_MESSAGE)
    try:
        payload = decode_access_token(token)
    except InvalidTokenError as error:
        raise _unauthorized(INVALID_TOKEN_MESSAGE) from error
    user = UserRepository(db).find_by_id(payload.user_id)
    if user is None:
        raise _unauthorized(INVALID_TOKEN_MESSAGE)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    """Allow the request only for users with the ``ADMIN`` role."""
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail=FORBIDDEN_MESSAGE
        )
    return user


AdminUser = Annotated[User, Depends(require_admin)]
