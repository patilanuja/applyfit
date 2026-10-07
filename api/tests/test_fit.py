import asyncio
import json

import pytest

from app.llm import LLMOutputError
from app.services.fit import Requirements, extract_requirements
from tests.fake_llm import FakeLLM

JOB_DESCRIPTION = """\
Senior Backend Engineer. You have 5+ years with Python and Postgres.
Terraform experience is a plus."""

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
