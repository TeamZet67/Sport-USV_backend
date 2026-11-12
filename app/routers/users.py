"""REST endpoints for the authenticated user's profile."""

from fastapi import APIRouter, status

from app.dependencies import CurrentUser
from app.models.user import User as UserModel
from app.schemas.error import ErrorResponse
from app.schemas.user import User

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=User,
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
def get_me(user: CurrentUser) -> UserModel:
    """Return the profile of the authenticated user."""
    return user
