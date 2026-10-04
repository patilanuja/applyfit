import asyncio
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import insert, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, create_async_engine

from app.config import Settings
from app.models import Resume, ResumeChunk, User
from app.services.retrieval import nearest_chunks
from tests.conftest import MakeToken, bearer
from tests.fake_llm import embedding
from tests.pdf import make_pdf

RESUME_CHUNKS = [
    "Built FastAPI services on Postgres",
    "Ran Kubernetes clusters with Terraform",
    "Led a team of six engineers",
    "Wrote React and TypeScript front ends",
]


async def _seed(conn: AsyncConnection, chunks: list[str]) -> uuid.UUID:
    """A resume with these chunks, embedded the way the fake provider does."""
    user_id, resume_id = uuid.uuid4(), uuid.uuid4()
    await conn.execute(insert(User).values(id=user_id))
    await conn.execute(
        insert(Resume).values(id=resume_id, user_id=user_id, filename="r", raw_text="")
    )
    await conn.execute(
        insert(ResumeChunk),
        [
            {
                "resume_id": resume_id,
                "chunk_index": index,
                "content": content,
                "embedding": embedding(content),
            }
            for index, content in enumerate(chunks)
        ],
    )
    return resume_id


async def _search(
    conn: AsyncConnection, resume_id: uuid.UUID, query: str, k: int = 3
) -> list[str]:
    session = AsyncSession(bind=conn)
    chunks = await nearest_chunks(session, resume_id, embedding(query), k)
    return [chunk.content for chunk in chunks]


def test_nearest_chunks_come_first(db_settings: Settings, database_url: str) -> None:
    async def run() -> list[str]:
        engine = create_async_engine(database_url)
        async with engine.connect() as conn:
            resume_id = await _seed(conn, RESUME_CHUNKS)
            found = await _search(conn, resume_id, "Kubernetes and Terraform", k=2)
        await engine.dispose()
        return found

    found = asyncio.run(run())

    assert found[0] == "Ran Kubernetes clusters with Terraform"
    assert len(found) == 2


def test_only_the_given_resume_is_searched(
    db_settings: Settings, database_url: str
) -> None:
    async def run() -> list[str]:
        engine = create_async_engine(database_url)
        async with engine.connect() as conn:
            resume_id = await _seed(conn, RESUME_CHUNKS)
            await _seed(conn, ["Kubernetes and Terraform"])  # someone else's
            found = await _search(conn, resume_id, "Kubernetes and Terraform", k=10)
        await engine.dispose()
        return found

    assert sorted(asyncio.run(run())) == sorted(RESUME_CHUNKS)


def test_finds_the_resume_through_the_index_among_closer_chunks(
    db_settings: Settings, database_url: str
) -> None:
    """Through the HNSW index, other resumes' chunks can crowd out this one's."""

    async def run() -> list[str]:
        engine = create_async_engine(database_url)
        async with engine.connect() as conn:
            resume_id = await _seed(conn, RESUME_CHUNKS)
            # More chunks nearer the query than the index's 40 first candidates.
            await _seed(conn, [f"Kubernetes and Terraform {i}" for i in range(100)])
            # Leaves the HNSW index as the only way to find a resume's chunks.
            await conn.execute(
                text(
                    "ALTER TABLE resume_chunks "
                    "DROP CONSTRAINT uq_resume_chunks_resume_id_chunk_index"
                )
            )
            await conn.execute(text("ANALYZE resume_chunks"))
            await conn.execute(text("SET LOCAL enable_seqscan = off"))
            found = await _search(conn, resume_id, "Kubernetes and Terraform")
            await conn.rollback()
        await engine.dispose()
        return found

    found = asyncio.run(run())

    assert len(found) == 3
    assert found[0] == "Ran Kubernetes clusters with Terraform"


def test_an_uploaded_resume_can_be_searched(
    api: TestClient, make_token: MakeToken, database_url: str
) -> None:
    pdf = make_pdf("Jordan Rivera\nRan Kubernetes clusters with Terraform")
    response = api.post(
        "/api/v1/resumes",
        files={"file": ("cv.pdf", pdf, "application/pdf")},
        headers=bearer(make_token()),
    )
    resume_id = uuid.UUID(response.json()["id"])

    async def run() -> list[str]:
        engine = create_async_engine(database_url)
        async with engine.connect() as conn:
            found = await _search(conn, resume_id, "Terraform")
        await engine.dispose()
        return found

    assert asyncio.run(run()) == [
        "Jordan Rivera\nRan Kubernetes clusters with Terraform"
    ]
