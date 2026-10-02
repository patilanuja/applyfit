"""Resume upload: the PDF is checked and its text kept; the file itself isn't stored."""

from collections.abc import Awaitable, Callable
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from fastapi import status as http
from pypdf import PdfReader
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.db import get_session
from app.errors import http_error_response
from app.models import Resume, User
from app.schemas.resume import ResumeOut

UPLOAD_PATH = "/api/v1/resumes"
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
# The multipart body adds a boundary and part headers around the file.
MULTIPART_OVERHEAD_BYTES = 64 * 1024
PDF_SIGNATURE = b"%PDF-"
TOO_LARGE = "The file must be 2 MB or smaller"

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


def _extract_text(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        text = "\n".join(page.extract_text() for page in reader.pages)
    # pypdf raises many exception types on a malformed file.
    except Exception as exc:
        raise HTTPException(
            http.HTTP_422_UNPROCESSABLE_CONTENT, "The file is not a readable PDF"
        ) from exc
    return text.replace("\x00", "")


@router.post("", response_model=ResumeOut, status_code=http.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile, user: CurrentUser, session: Session
) -> Resume:
    """Upload a PDF resume. Its text becomes the active resume."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(http.HTTP_413_CONTENT_TOO_LARGE, TOO_LARGE)
    if not data.startswith(PDF_SIGNATURE):
        raise HTTPException(
            http.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "The file must be a PDF"
        )
    text = _extract_text(data)

    # Locks the user's row so two uploads at once can't both end up active.
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    await session.execute(
        update(Resume)
        .where(Resume.user_id == user.id, Resume.is_active)
        .values(is_active=False)
    )
    resume = Resume(user_id=user.id, filename=_filename(file.filename), raw_text=text)
    session.add(resume)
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
