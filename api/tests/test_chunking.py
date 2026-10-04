import re

import pytest

from app.services.chunking import CHUNK_CHARS, OVERLAP_CHARS, chunk_text


def test_short_text_is_one_chunk_of_its_lines() -> None:
    assert chunk_text("  Ada Lovelace \n\nPython developer\n") == [
        "Ada Lovelace\nPython developer"
    ]


def test_no_text_no_chunks() -> None:
    assert chunk_text("") == []
    assert chunk_text("\n \n") == []


def test_packs_whole_lines_up_to_the_limit() -> None:
    assert chunk_text("aaaa\nbbbb\ncccc dddd eeee", max_chars=10) == [
        "aaaa\nbbbb",
        "cccc dddd",
        "eeee",
    ]


def test_a_short_last_line_starts_the_next_chunk() -> None:
    text = "Experience\n" + "x" * 30 + "\nAcme - Engineer\n" + "y" * 30

    assert chunk_text(text, max_chars=50) == [
        "Experience\n" + "x" * 30,
        "x" * 30 + "\nAcme - Engineer",
        "Acme - Engineer\n" + "y" * 30,
    ]


def test_a_long_last_line_is_not_repeated() -> None:
    long_line = "z" * (OVERLAP_CHARS + 1)

    # The long line would fit beside "next", but it's too long to repeat.
    assert chunk_text(f"a\n{long_line}\nnext", max_chars=OVERLAP_CHARS + 6) == [
        f"a\n{long_line}",
        "next",
    ]


def test_overlap_is_skipped_when_it_would_not_fit() -> None:
    assert chunk_text("a\nhead\n" + "w" * 8, max_chars=10) == ["a\nhead", "w" * 8]


def test_a_long_line_splits_at_spaces() -> None:
    assert chunk_text("one two three four", max_chars=9) == ["one two", "three", "four"]


def test_a_word_longer_than_a_chunk_is_cut() -> None:
    url = "https://example.com/" + "p" * 30

    chunks = chunk_text(url, max_chars=20)

    assert all(len(chunk) <= 20 for chunk in chunks)
    assert "".join(chunks) == url


@pytest.mark.parametrize("max_chars", [40, 120, CHUNK_CHARS])
def test_chunks_fit_and_keep_every_word_in_order(max_chars: int) -> None:
    lines = [
        f"- Built service {i} with " + " ".join(f"skill{i}x{j}" for j in range(i % 7))
        for i in range(60)
    ]
    text = "\n".join(lines)

    chunks = chunk_text(text, max_chars=max_chars)

    assert all(len(chunk) <= max_chars for chunk in chunks)
    words = re.findall(r"\S+", text)
    seen = [w for chunk in chunks for w in re.findall(r"\S+", chunk)]
    # Overlap repeats words, so the text's words are a subsequence of them.
    remaining = iter(seen)
    assert all(word in remaining for word in words)
