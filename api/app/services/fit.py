"""Fit analysis: how well a resume matches a job, as a small RAG pipeline."""

import uuid

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm import Completion, LLMProvider
from app.services.retrieval import nearest_chunks

# Resume chunks retrieved for each requirement.
CHUNKS_PER_REQUIREMENT = 3


class Requirements(BaseModel):
    must_have: list[str] = Field(
        description="Skills, tools and experience the job requires"
    )
    nice_to_have: list[str] = Field(
        description="Skills and experience the job lists as a plus"
    )
    seniority: str = Field(
        description='Level and years asked for, such as "senior, 5+ years"'
    )


EXTRACT_PROMPT = """\
Read the job description below and list what it asks for.

- must_have: the skills, tools and experience the job requires. Make each one \
a short phrase, such as "Python" or "3+ years of backend development".
- nice_to_have: the ones it calls preferred, a plus or a bonus.
- seniority: the level and years of experience asked for, such as \
"senior, 5+ years", or "not stated".

Reply with JSON only.

Job description:
{job_description}
"""


async def extract_requirements(
    llm: LLMProvider, job_description: str
) -> Completion[Requirements]:
    """The job's requirements, as the LLM reads them from its description."""
    prompt = EXTRACT_PROMPT.format(job_description=job_description)
    return await llm.complete_json(prompt, Requirements)


async def retrieve_evidence(
    session: AsyncSession,
    llm: LLMProvider,
    resume_id: uuid.UUID,
    requirements: list[str],
) -> list[str]:
    """The resume chunks nearest each requirement, each chunk once.

    Chunks come in requirement order, nearest first within each requirement.
    """
    if not requirements:
        return []
    queries = await llm.embed(requirements, purpose="query")
    evidence: dict[uuid.UUID, str] = {}
    for query in queries:
        for chunk in await nearest_chunks(
            session, resume_id, query, CHUNKS_PER_REQUIREMENT
        ):
            evidence.setdefault(chunk.id, chunk.content)
    return list(evidence.values())
