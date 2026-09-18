from fastapi import APIRouter

from app.auth import CurrentUser
from app.models import User
from app.schemas.user import UserOut

router = APIRouter(tags=["users"])


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    """The signed-in user's profile."""
    return user
