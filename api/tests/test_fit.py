import asyncio
import json
import uuid

import pytest
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import Settings
from app.llm import LLMOutputError
from app.models import Resume, ResumeChunk, User
from app.services.fit import Requirements, extract_requirements, retrieve_evidence
from tests.fake_llm import FakeLLM, embedding

JOB_DESCRIPTION = """\
Senior Backend Engineer. You have 5+ years with Python and Postgres.
Terraform experience is a plus."""

RESUME_CHUNKS = [
    "Built Python services on Postgres",
    "Ran Kubernetes clusters with Terraform",
    "Led a team of six engineers",
    "Wrote React and TypeScript front ends",
    "Tuned Postgres queries and indexes",
]

REQUIREMENTS = {
    "must_have": ["Python", "Postgres"],
    "nice_to_have": ["Terraform"],
    "seniority": "senior, 5+ years",
}


def test_requirements_are_extracted_from_the_job_description(llm: FakeLLM) -> None:
    llm.replies = [json.dumps(REQUIREMENTS)]

    completion = asyncio.run(extract_requirements(llm, JOB_DESCRIPTION))

    assert completion.value == Requirements(**REQUIREMENTS)
    assert completion.model == "fake-chat"
    assert JOB_DESCRIPTION in llm.prompts[0]


def test_extraction_rejects_a_reply_without_the_fields(llm: FakeLLM) -> None:
    llm.replies = ['{"skills": ["Python"]}']

    with pytest.raises(LLMOutputError):
        asyncio.run(extract_requirements(llm, JOB_DESCRIPTION))


async def _seed_resume(database_url: str, chunks: list[str]) -> uuid.UUID:
    """A user with a resume made of these chunks, embedded like the fake LLM does."""
    user_id, resume_id = uuid.uuid4(), uuid.uuid4()
    engine = create_async_engine(database_url)
    async with engine.begin() as conn:
        await conn.execute(insert(User).values(id=user_id))
        await conn.execute(
            insert(Resume).values(
                id=resume_id, user_id=user_id, filename="cv.pdf", raw_text=""
            )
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
    await engine.dispose()
    return resume_id


def _retrieve(database_url: str, llm: FakeLLM, requirements: list[str]) -> list[str]:
    async def run() -> list[str]:
        resume_id = await _seed_resume(database_url, RESUME_CHUNKS)
        engine = create_async_engine(database_url)
        async with AsyncSession(engine) as session:
            found = await retrieve_evidence(session, llm, resume_id, requirements)
        await engine.dispose()
        return found

    return asyncio.run(run())


def test_evidence_is_the_top_chunks_per_requirement_each_once(
    db_settings: Settings, database_url: str, llm: FakeLLM
) -> None:
    found = _retrieve(database_url, llm, ["Postgres", "Kubernetes and Terraform"])

    # The first requirement's nearest chunks lead.
    assert set(found[:2]) == {
        "Built Python services on Postgres",
        "Tuned Postgres queries and indexes",
    }
    assert "Ran Kubernetes clusters with Terraform" in found
    # Six results from five chunks must overlap; each chunk is kept once.
    assert len(found) == len(set(found))
    assert llm.embedded == [(["Postgres", "Kubernetes and Terraform"], "query")]


def test_no_requirements_means_no_evidence(
    db_settings: Settings, database_url: str, llm: FakeLLM
) -> None:
    assert _retrieve(database_url, llm, []) == []
    assert llm.embedded == []
