"""Score each labelled pair with the configured model and report the error.

Run it with `make eval`. It makes real model calls, so CI doesn't run it. It
needs Docker for a throwaway Postgres; the model comes from LLM_PROVIDER and
the other LLM settings, read from the environment or .env as the API reads them.
"""

import asyncio
import sys
import time
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from testcontainers.community.postgres import PostgresContainer

from app.config import get_settings
from app.db import create_engine, create_sessionmaker
from app.llm import LLMProvider, create_provider
from app.models import Resume, ResumeChunk, User
from app.services.chunking import chunk_text
from app.services.fit import analyze
from tests.eval.pairs import load_pairs

API_DIR = Path(__file__).resolve().parents[2]


async def _add_resume(
    sessionmaker: async_sessionmaker[AsyncSession], llm: LLMProvider, text: str
) -> uuid.UUID:
    """Store the resume chunked and embedded, as an upload does."""
    chunks = chunk_text(text)
    vectors = await llm.embed(chunks)
    async with sessionmaker() as session:
        user = User()
        session.add(user)
        await session.flush()
        resume = Resume(user_id=user.id, filename="eval.txt", raw_text=text)
        session.add(resume)
        await session.flush()
        session.add_all(
            ResumeChunk(
                resume_id=resume.id, chunk_index=i, content=content, embedding=vector
            )
            for i, (content, vector) in enumerate(zip(chunks, vectors, strict=True))
        )
        await session.commit()
        return resume.id


async def _evaluate(database_url: str) -> None:
    settings = get_settings()
    llm = create_provider(settings)
    engine = create_engine(database_url)
    sessionmaker = create_sessionmaker(engine)
    errors: list[int] = []
    failed = 0
    models: set[str] = set()
    print(f"{'pair':<34}{'label':>6}{'score':>7}{'error':>7}{'time':>8}")
    try:
        for pair in load_pairs():
            started = time.monotonic()
            try:
                resume_id = await _add_resume(sessionmaker, llm, pair.resume)
                completion = await analyze(
                    sessionmaker, llm, resume_id, pair.job_description
                )
            except Exception as exc:
                failed += 1
                seconds = f"{time.monotonic() - started:.0f} s"
                print(f"{pair.id:<34}{pair.score:>6}{'-':>7}{'-':>7}{seconds:>8}")
                print(f"  failed: {exc!r}"[:200])
                continue
            seconds = f"{time.monotonic() - started:.0f} s"
            score = completion.value.score
            models.add(completion.model)
            errors.append(abs(score - pair.score))
            print(f"{pair.id:<34}{pair.score:>6}{score:>7}{errors[-1]:>7}{seconds:>8}")
    finally:
        await llm.aclose()
        await engine.dispose()
    print()
    print(f"Provider: {llm.name}, model: {', '.join(sorted(models)) or 'none'}")
    if errors:
        mae = sum(errors) / len(errors)
        print(f"Mean absolute error: {mae:.1f} over {len(errors)} pairs", end="")
    else:
        print("No pair was scored", end="")
    print(f", {failed} failed" if failed else "")


def main() -> None:
    # One row per pair as it finishes, even when the output is piped.
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[union-attr]
    with PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        config = Config(API_DIR / "alembic.ini")
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(config, "head")
        asyncio.run(_evaluate(url))


if __name__ == "__main__":
    main()
