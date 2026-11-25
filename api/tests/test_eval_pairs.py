import re

from app.services.resume_text import MAX_RESUME_CHARS
from tests.eval.pairs import EVAL_DIR, load_pairs

# The API's limit on job descriptions (schemas/application.py).
MAX_JOB_DESCRIPTION = 12_000


def test_there_are_ten_pairs_each_labelled_once() -> None:
    pairs = load_pairs()
    ids = [pair.id for pair in pairs]
    assert len(ids) == len(set(ids)) == 10
    assert sorted(ids) == sorted(p.name for p in (EVAL_DIR / "pairs").iterdir())


def test_each_label_is_the_sum_of_its_rubric_points() -> None:
    for pair in load_pairs():
        points = [
            (int(got), int(out_of))
            for got, out_of in re.findall(r"(\d+)/(\d+)", pair.why)
        ]
        assert [out_of for _, out_of in points] == [60, 20, 20], pair.id
        assert all(got <= out_of for got, out_of in points), pair.id
        assert sum(got for got, _ in points) == pair.score, pair.id


def test_pairs_fit_what_the_api_accepts() -> None:
    for pair in load_pairs():
        assert 0 < len(pair.job_description) <= MAX_JOB_DESCRIPTION, pair.id
        assert 0 < len(pair.resume) <= MAX_RESUME_CHARS, pair.id
