"""REST endpoints for creating an account and logging in."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User as UserModel
from app.schemas.error import ErrorResponse
from app.schemas.user import AuthResponse, LoginRequest, RegisterRequest, User
from app.security import TOKEN_TYPE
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
    },
)
def login(
    data: LoginRequest, service: Service, response: Response
) -> AuthResponse:
    """Check the credentials and set the JWT as an HttpOnly cookie."""
    try:
        token, expires_in, user = service.login(data)
    except InvalidCredentialsError as error:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
            headers={"WWW-Authenticate": TOKEN_TYPE},
        ) from error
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
def logout(response: Response) -> None:
    """Delete the auth cookie (scripts cannot remove an HttpOnly cookie)."""
    settings = get_settings()
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
    )
