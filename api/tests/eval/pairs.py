"""Hand-labelled resume and job pairs, to measure how far fit scores are off.

Each label applies the scoring rubric by hand (must-haves 60, nice-to-haves 20,
seniority 20), and its `why` gives the points for each part.
"""

import json
from pathlib import Path

from pydantic import BaseModel, Field

EVAL_DIR = Path(__file__).parent


class EvalPair(BaseModel):
    id: str
    score: int = Field(ge=0, le=100)
    why: str
    resume: str
    job_description: str


def load_pairs() -> list[EvalPair]:
    labels = json.loads((EVAL_DIR / "labels.json").read_text())
    return [
        EvalPair(
            **label,
            resume=(EVAL_DIR / "pairs" / label["id"] / "resume.txt").read_text(),
            job_description=(EVAL_DIR / "pairs" / label["id"] / "job.txt").read_text(),
        )
        for label in labels
    ]
