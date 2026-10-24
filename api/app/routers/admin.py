"""Operator routes, called by scheduled jobs rather than by users."""

import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from app.auth import bearer
from app.config import Settings
from app.llm import LLM, LLMError
from app.services.guest_seed import seed_guest

logger = logging.getLogger(__name__)

# Left out of the OpenAPI spec, and so of the web app's client.
router = APIRouter(prefix="/admin", tags=["admin"], include_in_schema=False)


def require_admin(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """Allow only requests that carry ADMIN_TOKEN as a bearer token."""
    settings: Settings = request.app.state.settings
    expected = settings.admin_token.get_secret_value()
    if not expected:
        # Turned off: answer as if the route didn't exist.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    given = credentials.credentials if credentials else ""
    if not secrets.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid admin token",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.post(
    "/reset-guest",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def reset_guest(request: Request, llm: LLM) -> None:
    """Replace the guest account's data with fresh demo data."""
    try:
        await seed_guest(request.app.state.sessionmaker, llm)
    except LLMError as exc:
        logger.warning("Resetting the guest account failed: %s", exc)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The model is unavailable, so the guest data was left as it was",
        ) from exc
