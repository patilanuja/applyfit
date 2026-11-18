"""Resume chunks: stored with their embeddings, and searched by cosine distance."""

import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Resume, ResumeChunk


async def add_resume(
    session: AsyncSession,
    resume: Resume,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    """Add the resume and its chunks, each with its embedding, to the session."""
    session.add(resume)
    await session.flush()
    session.add_all(
        ResumeChunk(
            resume_id=resume.id, chunk_index=index, content=content, embedding=vector
        )
        for index, (content, vector) in enumerate(zip(chunks, embeddings, strict=True))
    )


async def nearest_chunks(
    session: AsyncSession, resume_id: uuid.UUID, query: list[float], k: int = 3
) -> list[ResumeChunk]:
    """The resume's k chunks nearest the query embedding, nearest first."""
    # The HNSW index finds the nearest chunks of every resume, then the filter
    # keeps this one's. Without an iterative scan it stops after ef_search (40)
    # candidates, which can all belong to other resumes.
    await session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    chunks = await session.scalars(
        select(ResumeChunk)
        .where(ResumeChunk.resume_id == resume_id)
        .order_by(ResumeChunk.embedding.cosine_distance(query))
        .limit(k)
    )
    return list(chunks)
