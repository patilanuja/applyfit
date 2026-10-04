"""Resume text in chunks small enough to cite as evidence for one skill."""

from collections.abc import Iterator

CHUNK_CHARS = 800
# A short last line, usually a heading, is repeated at the start of the next
# chunk, so the bullets under it keep their context.
OVERLAP_CHARS = 200


def _pieces(line: str, max_chars: int) -> Iterator[str]:
    """The line, split at spaces where it's longer than max_chars."""
    while len(line) > max_chars:
        cut = line.rfind(" ", 0, max_chars + 1)
        if cut <= 0:  # one word longer than a chunk, such as a long URL
            cut = max_chars
        yield line[:cut].rstrip()
        line = line[cut:].lstrip()
    if line:
        yield line


def chunk_text(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    """Whole lines packed into chunks of at most max_chars.

    Lines keep a resume's bullets and headings in one piece; only a line longer
    than a chunk is split.
    """
    lines = [
        piece for line in text.split("\n") for piece in _pieces(line.strip(), max_chars)
    ]
    chunks: list[str] = []
    current: list[str] = []
    for line in lines:
        if current and len("\n".join([*current, line])) > max_chars:
            chunks.append("\n".join(current))
            last = current[-1]
            fits = len(last) + 1 + len(line) <= max_chars
            current = [last] if len(last) <= OVERLAP_CHARS and fits else []
        current.append(line)
    if current:
        chunks.append("\n".join(current))
    return chunks
