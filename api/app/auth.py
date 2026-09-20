import re
import time
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db import get_session
from app.models import User

ALGORITHM = "HS256"
AUDIENCE = "applyfit-api"
WEB_ISSUER = "applyfit-web"
# Guest tokens are signed by the API itself.
API_ISSUER = "applyfit-api"
TOKEN_TTL_SECONDS = 15 * 60

GITHUB_SUBJECT = re.compile(r"github:(\d+)")
GUEST_SUBJECT = "guest"

bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def decode_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            settings.auth_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            audience=AUDIENCE,
            issuer=[WEB_ISSUER, API_ISSUER],
            options={"require": ["sub", "exp", "iat", "aud", "iss"]},
        )
    except jwt.InvalidTokenError as exc:
        raise _unauthorized("Invalid or expired token") from exc


def mint_guest_token(settings: Settings) -> str:
    now = int(time.time())
    payload = {
        "sub": GUEST_SUBJECT,
        "name": "Guest",
        "iss": API_ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + TOKEN_TTL_SECONDS,
    }
    return jwt.encode(payload, settings.auth_secret.get_secret_value(), ALGORITHM)


async def _get_or_create_guest(session: AsyncSession) -> User:
    guest = await session.scalar(select(User).where(User.is_guest))
    if guest is None:
        # A unique index allows one guest; ON CONFLICT covers a concurrent insert.
        await session.execute(
            insert(User).values(is_guest=True, name="Guest").on_conflict_do_nothing()
        )
        await session.commit()
        guest = await session.scalar(select(User).where(User.is_guest))
        assert guest is not None
    return guest


async def _upsert_github_user(
    session: AsyncSession, github_id: int, claims: dict[str, Any]
) -> User:
    profile = {
        "email": claims.get("email"),
        "name": claims.get("name"),
        "avatar_url": claims.get("picture"),
    }
    user = await session.scalar(select(User).where(User.github_id == github_id))
    if user is None:
        # ON CONFLICT: two first requests from the same new user can race.
        await session.execute(
            insert(User)
            .values(github_id=github_id, **profile)
            .on_conflict_do_nothing(index_elements=[User.github_id])
        )
        await session.commit()
        user = await session.scalar(select(User).where(User.github_id == github_id))
        assert user is not None
    elif any(getattr(user, field) != value for field, value in profile.items()):
        for field, value in profile.items():
            setattr(user, field, value)
        await session.commit()
    return user


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    """Verify the bearer token and return its user, creating it on first sign-in."""
    if credentials is None:
        raise _unauthorized("Not authenticated")
    claims = decode_token(credentials.credentials, request.app.state.settings)
    if claims["sub"] == GUEST_SUBJECT:
        return await _get_or_create_guest(session)
    match = GITHUB_SUBJECT.fullmatch(claims["sub"])
    if match is None:
        raise _unauthorized("Unknown token subject")
    return await _upsert_github_user(session, int(match.group(1)), claims)


CurrentUser = Annotated[User, Depends(get_current_user)]
