"""Turns a PDF's bytes into clean plain text for matching and embedding."""

import re
import unicodedata
from io import BytesIO

from pypdf import PdfReader

# Room for a long multi-page resume; the rest is cut off.
MAX_RESUME_CHARS = 20_000


class UnreadablePdf(ValueError):
    """The PDF gave no usable text; the message says why, for the user."""


def clean_text(text: str) -> str:
    # NFKC turns ligatures such as "ﬁ" into "fi" and odd spaces into plain ones,
    # so skills match the job description's spelling.
    text = unicodedata.normalize("NFKC", text).replace("\x00", "")
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def extract_text(data: bytes) -> str:
    """The PDF's text, cleaned and capped. Slow on big files: run it in a thread."""
    try:
        reader = PdfReader(BytesIO(data))
        # Many PDFs are encrypted with an empty password only to set permissions.
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnreadablePdf(
                "The PDF is password-protected. Upload a copy without a password."
            )
        pages = [page.extract_text() for page in reader.pages]
    except UnreadablePdf:
        raise
    # pypdf raises many exception types on a malformed file.
    except Exception as exc:
        raise UnreadablePdf("The file is not a readable PDF") from exc

    text = clean_text("\n".join(pages))
    if not text:
        raise UnreadablePdf(
            "We couldn't find any text in this PDF. Scanned resumes aren't "
            "supported yet; export it from your editor as a PDF instead."
        )
    return text[:MAX_RESUME_CHARS]
