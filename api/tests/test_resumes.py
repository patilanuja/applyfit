import asyncio
import uuid

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.main import create_app
from app.models import Resume, ResumeChunk
from app.routers.resumes import MAX_UPLOAD_BYTES, _filename
from tests.conftest import MakeToken, bearer
from tests.fake_llm import FakeLLM, embedding
from tests.pdf import make_pdf

URL = "/api/v1/resumes"
RESUME = make_pdf("Ada Lovelace\nPython developer", "Skills: SQL, FastAPI")


@pytest.fixture
def auth(make_token: MakeToken) -> dict[str, str]:
    return bearer(make_token("github:1"))


def _upload(
    api: TestClient,
    auth: dict[str, str],
    data: bytes = RESUME,
    filename: str = "resume.pdf",
) -> httpx.Response:
    return api.post(
        URL, files={"file": (filename, data, "application/pdf")}, headers=auth
    )


async def _count_active(database_url: str) -> int:
    engine = create_async_engine(database_url)
    async with engine.connect() as conn:
        count = await conn.scalar(
            select(func.count()).select_from(Resume).where(Resume.is_active)
        )
    await engine.dispose()
    return count or 0


def test_upload_keeps_the_text(api: TestClient, auth: dict[str, str]) -> None:
    response = _upload(api, auth)

    assert response.status_code == 201, response.text
    resume = response.json()
    assert resume["filename"] == "resume.pdf"
    assert "Python developer" in resume["raw_text"]
    assert "Skills: SQL, FastAPI" in resume["raw_text"]
    assert api.get(f"{URL}/active", headers=auth).json() == resume


async def _fetch_chunks(
    database_url: str, resume_id: str
) -> list[tuple[int, str, list[float]]]:
    engine = create_async_engine(database_url)
    async with engine.connect() as conn:
        rows = await conn.execute(
            select(ResumeChunk.chunk_index, ResumeChunk.content, ResumeChunk.embedding)
            .where(ResumeChunk.resume_id == uuid.UUID(resume_id))
            .order_by(ResumeChunk.chunk_index)
        )
        chunks = [(index, content, list(vector)) for index, content, vector in rows]
    await engine.dispose()
    return chunks


def test_upload_stores_embedded_chunks(
    api: TestClient, auth: dict[str, str], database_url: str, llm: FakeLLM
) -> None:
    resume = _upload(api, auth).json()

    chunks = asyncio.run(_fetch_chunks(database_url, resume["id"]))
    assert [(index, content) for index, content, _ in chunks] == [
        (0, resume["raw_text"])
    ]
    assert chunks[0][2] == pytest.approx(embedding(resume["raw_text"]), abs=1e-6)
    assert llm.embedded == [([resume["raw_text"]], "document")]


def test_a_model_outage_saves_nothing(
    api: TestClient, auth: dict[str, str], database_url: str, llm: FakeLLM
) -> None:
    _upload(api, auth, filename="kept.pdf")
    llm.down = True

    response = _upload(api, auth, make_pdf("Rust developer"), filename="new.pdf")

    assert response.status_code == 503
    assert response.json()["error"]["message"] == (
        "Your resume couldn't be processed right now. Try again in a minute."
    )
    assert api.get(f"{URL}/active", headers=auth).json()["filename"] == "kept.pdf"
    assert asyncio.run(_count_active(database_url)) == 1


def test_new_upload_replaces_the_active_resume(
    api: TestClient, auth: dict[str, str], database_url: str
) -> None:
    _upload(api, auth, filename="old.pdf")
    _upload(api, auth, make_pdf("Rust developer"), filename="new.pdf")

    active = api.get(f"{URL}/active", headers=auth).json()
    assert active["filename"] == "new.pdf"
    assert "Rust developer" in active["raw_text"]
    assert asyncio.run(_count_active(database_url)) == 1


def test_concurrent_uploads_leave_one_active(
    db_settings: Settings, make_token: MakeToken, database_url: str
) -> None:
    async def run() -> list[int]:
        app = create_app(db_settings)
        auth = bearer(make_token())
        files = {"file": ("resume.pdf", RESUME, "application/pdf")}
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver"
            ) as client,
        ):
            responses = await asyncio.gather(
                *(client.post(URL, files=files, headers=auth) for _ in range(4))
            )
        return [r.status_code for r in responses]

    assert asyncio.run(run()) == [201] * 4
    assert asyncio.run(_count_active(database_url)) == 1


def test_no_resume_yet(api: TestClient, auth: dict[str, str]) -> None:
    response = api.get(f"{URL}/active", headers=auth)

    assert response.status_code == 404
    assert response.json()["error"]["message"] == "No resume uploaded yet"


def test_rejects_a_file_that_is_not_a_pdf(
    api: TestClient, auth: dict[str, str]
) -> None:
    response = _upload(api, auth, b"PK\x03\x04 a zip, not a PDF", "resume.pdf")

    assert response.status_code == 415
    assert response.json()["error"] == {
        "code": "unsupported_media_type",
        "message": "The file must be a PDF",
    }


def test_rejects_a_pdf_that_cannot_be_read(
    api: TestClient, auth: dict[str, str]
) -> None:
    response = _upload(api, auth, b"%PDF-1.4\nnot really a PDF")

    assert response.status_code == 422
    assert response.json()["error"]["message"] == "The file is not a readable PDF"


def test_rejects_a_large_upload_before_reading_it(
    api: TestClient, auth: dict[str, str]
) -> None:
    response = _upload(api, auth, RESUME + b"\n%" * MAX_UPLOAD_BYTES)

    assert response.status_code == 413
    assert response.json()["error"]["message"] == "The file must be 2 MB or smaller"


def test_rejects_a_file_just_over_the_limit(
    api: TestClient, auth: dict[str, str]
) -> None:
    # Small enough to pass the Content-Length check, so the route measures it.
    padding = b"%" * (MAX_UPLOAD_BYTES + 1 - len(RESUME))
    response = _upload(api, auth, RESUME + padding)

    assert response.status_code == 413


def test_accepts_a_file_at_the_limit(api: TestClient, auth: dict[str, str]) -> None:
    # Comment bytes after %%EOF; pypdf reads the PDF from its end.
    padding = b"%" * (MAX_UPLOAD_BYTES - len(RESUME))
    response = _upload(api, auth, RESUME + padding)

    assert response.status_code == 201, response.text


def test_keeps_only_the_base_filename(api: TestClient, auth: dict[str, str]) -> None:
    response = _upload(api, auth, filename="C:\\Users\\ada\\cv.pdf")

    assert response.json()["filename"] == "cv.pdf"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("/home/ada/cv.pdf", "cv.pdf"),
        ("cv\x00.pdf", "cv.pdf"),
        ("x" * 300 + ".pdf", "x" * 255),
        ("", "resume.pdf"),
        (None, "resume.pdf"),
    ],
)
def test_filename(name: str | None, expected: str) -> None:
    assert _filename(name) == expected


def test_requires_a_file(api: TestClient, auth: dict[str, str]) -> None:
    response = api.post(URL, files={"other": ("x.pdf", RESUME)}, headers=auth)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "file"


def test_requires_sign_in(api: TestClient) -> None:
    assert _upload(api, {}).status_code == 401
    assert api.get(f"{URL}/active").status_code == 401


def test_explains_a_pdf_without_text(api: TestClient, auth: dict[str, str]) -> None:
    response = _upload(api, auth, make_pdf(""))

    assert response.status_code == 422
    assert "couldn't find any text" in response.json()["error"]["message"]
    assert api.get(f"{URL}/active", headers=auth).status_code == 404
