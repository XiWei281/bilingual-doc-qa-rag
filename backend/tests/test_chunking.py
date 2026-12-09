import pytest

from app.services.chunking import chunk_text


def test_short_text_is_one_chunk():
    assert chunk_text("  Xin chào thế giới.  ", 1000, 150) == ["Xin chào thế giới."]


def test_chunks_respect_size_and_overlap():
    words = " ".join(f"từ{i}" for i in range(2000))
    chunks = chunk_text(words, 200, 40)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    # consecutive chunks share some text (overlap)
    for a, b in zip(chunks, chunks[1:], strict=False):
        assert b.split()[0] in a
    # nothing is lost: every word appears somewhere
    joined = " ".join(chunks)
    assert all(f"từ{i}" in joined.split() for i in range(2000))


def test_never_splits_a_word():
    words = " ".join(f"word{i}" for i in range(500))
    for chunk in chunk_text(words, 120, 30):
        for token in chunk.split():
            assert token.startswith("word") and token[4:].isdigit()


def test_prefers_paragraph_then_sentence_boundary():
    para1 = "A" * 50 + ". " + "B" * 60
    para2 = "C" * 80
    chunks = chunk_text(f"{para1}\n\n{para2}", 150, 0)
    assert chunks[0] == para1
    sentences = ("Câu số một khá dài. " * 10).strip()
    first = chunk_text(sentences, 100, 0)[0]
    assert first.endswith(".")


def test_hard_cut_when_no_boundary():
    chunks = chunk_text("x" * 250, 100, 10)
    assert [len(c) for c in chunks] == [100, 100, 70]


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("abc", 100, 100)
