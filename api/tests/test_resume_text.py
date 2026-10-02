from io import BytesIO

import pytest
from pypdf import PdfWriter

from app.services.resume_text import (
    MAX_RESUME_CHARS,
    UnreadablePdf,
    clean_text,
    extract_text,
)
from tests.pdf import make_pdf


def _encrypt(pdf: bytes, user_password: str) -> bytes:
    writer = PdfWriter(clone_from=BytesIO(pdf))
    writer.encrypt(user_password, owner_password="owner", algorithm="RC4-128")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def test_extracts_every_page() -> None:
    text = extract_text(make_pdf("Ada Lovelace\nPython developer", "Skills: SQL"))

    assert text == "Ada Lovelace\nPython developer\nSkills: SQL"


def test_cleans_spacing_ligatures_and_nul() -> None:
    raw = "  ﬁnance   and\u00a0Python\t\x00\n\n\n\nﬂuent in   SQL  "

    assert clean_text(raw) == "finance and Python\n\nfluent in SQL"


def test_caps_the_text() -> None:
    line = "Python developer with ten years of backend work."
    pages = ["\n".join([line] * 40)] * 12

    assert len(extract_text(make_pdf(*pages))) == MAX_RESUME_CHARS


def test_reads_a_pdf_encrypted_with_an_empty_password() -> None:
    pdf = _encrypt(make_pdf("Ada Lovelace"), user_password="")

    assert extract_text(pdf) == "Ada Lovelace"


def test_refuses_a_password_protected_pdf() -> None:
    pdf = _encrypt(make_pdf("Ada Lovelace"), user_password="secret")

    with pytest.raises(UnreadablePdf, match="password-protected"):
        extract_text(pdf)


def test_refuses_a_pdf_without_text() -> None:
    # Like a scan: the page has no text layer.
    with pytest.raises(UnreadablePdf, match="couldn't find any text"):
        extract_text(make_pdf(""))


def test_refuses_a_broken_pdf() -> None:
    with pytest.raises(UnreadablePdf, match="not a readable PDF"):
        extract_text(b"%PDF-1.4\nnot really a PDF")
