from fastapi import APIRouter, Request

from app.auth import mint_guest_token
from app.schemas.auth import TokenOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/guest")
async def guest_login(request: Request) -> TokenOut:
    """Issue a token for the shared guest account. No sign-up needed."""
    return TokenOut(token=mint_guest_token(request.app.state.settings))
