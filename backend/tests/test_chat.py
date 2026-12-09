from types import SimpleNamespace

from app.services.chat import build_contents, cited_sources
from app.services.retrieval import Source


def src(n, **kw):
    base = dict(
        chunk_id=None,
        document_id="00000000-0000-0000-0000-000000000001",
        filename="hd.pdf",
        page=None,
        sheet=None,
        ocr=False,
        content=f"content {n}",
        score=0.03,
        vector_similarity=0.8,
    )
    return Source(n=n, **(base | kw))


def test_cited_sources_keeps_only_mentioned_and_ignores_unknown():
    sources = [src(1), src(2), src(3)]
    cited = cited_sources("A [1]. B [3][1]. C [7].", sources)
    assert [c["n"] for c in cited] == [1, 3]
    assert cited[0]["snippet"] == "content 1" and cited[0]["filename"] == "hd.pdf"


def test_cited_sources_none():
    assert cited_sources("Không có nguồn.", [src(1)]) == []


def test_build_contents_history_sources_question():
    history = [
        SimpleNamespace(role="user" if i % 2 == 0 else "assistant", content=f"m{i}")
        for i in range(8)
    ]
    sources = [src(1, page=3), src(2, sheet="Lương", filename="b.xlsx"), src(3, filename="c.md")]
    contents = build_contents(history, sources, "Còn cái thứ hai?")
    assert len(contents) == 7  # last 6 messages + the question turn
    assert [c.role for c in contents[:2]] == ["user", "model"]
    assert contents[0].parts[0].text == "m2"
    last = contents[-1].parts[0].text
    assert "[1] (hd.pdf, trang 3) content 1" in last
    assert "[2] (b.xlsx, sheet Lương) content 2" in last
    assert "[3] (c.md) content 3" in last
    assert last.endswith("CÂU HỎI: Còn cái thứ hai?")
