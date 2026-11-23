import asyncio

from sqlalchemy import select, text

from app.config import Settings
from app.db import create_sessionmaker
from app.models import Base, User
from tests.conftest import open_engine


async def _table_names(database_url: str) -> set[str]:
    async with open_engine(database_url) as engine, engine.connect() as conn:
        result = await conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        names = set(result.scalars())
        extension = await conn.scalar(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        )
    assert extension == "vector"
    return names


def test_migrations_create_every_table(database_url: str) -> None:
    names = asyncio.run(_table_names(database_url))
    assert names == set(Base.metadata.tables) | {"alembic_version"}


async def _round_trip(database_url: str) -> User:
    async with open_engine(database_url) as engine:
        sessionmaker = create_sessionmaker(engine)
        async with sessionmaker() as session:
            session.add(User(github_id=42, name="Ada"))
            await session.commit()
        async with sessionmaker() as session:
            user = await session.scalar(select(User).where(User.github_id == 42))
    assert user is not None
    return user


def test_session_round_trip(db_settings: Settings) -> None:
    user = asyncio.run(_round_trip(db_settings.database_url))
    assert user.name == "Ada"
    assert user.is_guest is False
    assert user.created_at is not None
