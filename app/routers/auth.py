"""REST endpoints for creating an account and logging in."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import RequestToken
from app.models.user import User as UserModel
from app.rate_limit import (
    login_key,
    login_limiter,
    too_many_attempts_message,
)
from app.schemas.error import ErrorResponse
from app.schemas.user import AuthResponse, LoginRequest, RegisterRequest, User
from app.security import TOKEN_TYPE, revoke_access_token
from app.services.auth_service import (
    AuthService,
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


def get_auth_service(db: Annotated[Session, Depends(get_db)]) -> AuthService:
    """Build the auth service for the current request."""
    return AuthService(db)


Service = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/register",
    response_model=User,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
)
def register(data: RegisterRequest, service: Service) -> UserModel:
    """Create a student account with a USV email address."""
    try:
        return service.register(data)
    except EmailAlreadyRegisteredError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=str(error)
        ) from error


@router.post(
    "/login",
    response_model=AuthResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse},
    },
)
def login(
    data: LoginRequest,
    service: Service,
    request: Request,
    response: Response,
) -> AuthResponse:
    """Check the credentials and set the JWT as an HttpOnly cookie.

    After too many failed attempts for the same email from the same
    address, further attempts are refused with 429 for a while (KAN-58).
    """
    key = login_key(
        data.email, request.client.host if request.client else None
    )
    wait = login_limiter.retry_after(key)
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail=too_many_attempts_message(wait),
            headers={"Retry-After": str(wait)},
        )
    try:
        token, expires_in, user = service.login(data)
    except InvalidCredentialsError as error:
        login_limiter.record_failure(key)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
            headers={"WWW-Authenticate": TOKEN_TYPE},
        ) from error
    login_limiter.reset(key)
    settings = get_settings()
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        max_age=expires_in,
        path="/",
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
    )
    return AuthResponse(
        expires_in=expires_in,
        user=User.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, token: RequestToken) -> None:
    """Revoke the current token and delete the auth cookie.

    Scripts cannot remove an HttpOnly cookie, so the server deletes it. The
    token itself is revoked too, so a copy of it stops working (KAN-59).
    """
    if token:
        revoke_access_token(token)
    settings = get_settings()
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
    )
