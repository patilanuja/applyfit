"""Resume upload: the PDF is checked and its text kept; the file itself isn't stored."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi import status as http
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.errors import http_error_response
from app.llm import LLM, LLMError
from app.models import Resume, ResumeChunk, User
from app.schemas.resume import ResumeOut
from app.services.chunking import chunk_text
from app.services.resume_text import UnreadablePdf, extract_text

UPLOAD_PATH = "/api/v1/resumes"
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
# The multipart body adds a boundary and part headers around the file.
MULTIPART_OVERHEAD_BYTES = 64 * 1024
PDF_SIGNATURE = b"%PDF-"
TOO_LARGE = "The file must be 2 MB or smaller"

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/resumes", tags=["resumes"])

Session = Annotated[AsyncSession, Depends(get_session)]


async def limit_upload_size(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Refuse an oversized upload by its Content-Length, before the body is read.

    FastAPI reads a form before any route code runs, so the route's own size check
    only helps when the length isn't declared.
    """
    length = request.headers.get("content-length", "")
    if (
        request.method == "POST"
        and request.url.path == UPLOAD_PATH
        and length.isdigit()
        and int(length) > MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD_BYTES
    ):
        return http_error_response(http.HTTP_413_CONTENT_TOO_LARGE, TOO_LARGE)
    return await call_next(request)


def _filename(name: str | None) -> str:
    # Only the base name, from a Windows or POSIX path, without NULs Postgres
    # can't store, within the column's 255 characters.
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1].replace("\x00", "")
    return base[:255] or "resume.pdf"


@router.post("", response_model=ResumeOut, status_code=http.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile, user: CurrentUser, session: Session, llm: LLM
) -> Resume:
    """Upload a PDF resume. Its text, chunked and embedded, becomes the active one."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(http.HTTP_413_CONTENT_TOO_LARGE, TOO_LARGE)
    if not data.startswith(PDF_SIGNATURE):
        raise HTTPException(
            http.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "The file must be a PDF"
        )
    try:
        # Parsing is CPU-bound; a thread keeps other requests moving meanwhile.
        text = await asyncio.to_thread(extract_text, data)
    except UnreadablePdf as exc:
        raise HTTPException(http.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    chunks = chunk_text(text)
    try:
        # Before the lock below, so a slow model doesn't hold it.
        embeddings = await llm.embed(chunks)
    except LLMError as exc:
        logger.warning("Embedding a resume failed: %s", exc)
        raise HTTPException(
            http.HTTP_503_SERVICE_UNAVAILABLE,
            "Your resume couldn't be processed right now. Try again in a minute.",
        ) from exc

    # Locks the user's row so two uploads at once can't both end up active.
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    await session.execute(
        update(Resume)
        .where(Resume.user_id == user.id, Resume.is_active)
        .values(is_active=False)
    )
    resume = Resume(user_id=user.id, filename=_filename(file.filename), raw_text=text)
    session.add(resume)
    await session.flush()
    session.add_all(
        ResumeChunk(
            resume_id=resume.id, chunk_index=index, content=content, embedding=vector
        )
        for index, (content, vector) in enumerate(zip(chunks, embeddings, strict=True))
    )
    await session.commit()
    await session.refresh(resume)
    return resume


@router.get("/active", response_model=ResumeOut)
async def active_resume(user: CurrentUser, session: Session) -> Resume:
    """The resume that fit analyses use."""
    resume = await session.scalar(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active)
    )
    if resume is None:
        raise HTTPException(http.HTTP_404_NOT_FOUND, "No resume uploaded yet")
    return resume
