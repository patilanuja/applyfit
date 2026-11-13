from collections.abc import AsyncIterator
from typing import Annotated

import sqlalchemy.ext.asyncio
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def create_engine(database_url: str) -> AsyncEngine:
    # pool_pre_ping drops connections the server closed, e.g. after Neon scales to zero.
    # Looked up on the module at call time, so OpenTelemetry's wrapper applies.
    return sqlalchemy.ext.asyncio.create_async_engine(database_url, pool_pre_ping=True)


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request."""
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session:
        yield session


Session = Annotated[AsyncSession, Depends(get_session)]
