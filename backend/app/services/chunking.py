"""Character-based chunking (spec 9.2): prefer paragraph, then sentence, then word breaks."""

import re

# Strongest boundary first. Each pattern matches the separator; the cut goes after it.
_BOUNDARIES = [re.compile(r"\n\n"), re.compile(r"[.!?…](?=\s)|\n"), re.compile(r"\s")]


def _cut_point(text: str, size: int) -> int:
    """Where to end a chunk that starts at 0, no later than `size`."""
    window = text[:size]
    for pattern in _BOUNDARIES:
        ends = [m.end() for m in pattern.finditer(window)]
        # ignore boundaries in the first half: they would make tiny chunks
        ends = [e for e in ends if e > size // 2]
        if ends:
            return ends[-1]
    return size


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    if not 0 <= overlap < size:
        raise ValueError("overlap must be in [0, size)")
    text = text.strip()
    chunks: list[str] = []
    start = 0
    while start < len(text):
        rest = text[start:]
        if len(rest) <= size:
            chunks.append(rest.strip())
            break
        cut = _cut_point(rest, size)
        chunks.append(rest[:cut].strip())
        # step back by `overlap`, then forward to a word start so no word is split
        next_start = start + cut - overlap
        space = text.find(" ", next_start, start + cut)
        if overlap and space != -1:
            next_start = space + 1
        start = max(next_start, start + 1)
    return [c for c in chunks if c]
