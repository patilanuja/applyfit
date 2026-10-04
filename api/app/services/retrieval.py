"""The parts of a resume closest to a piece of text, by cosine distance."""

import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ResumeChunk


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
