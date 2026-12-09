import uuid

from app.db.models import Chunk, Document
from app.services import retrieval


def unit(i: int, dim: int = 768) -> list[float]:
    v = [0.0] * dim
    v[i] = 1.0
    return v


def add_doc(db, name, chunks, status="ready"):
    doc = Document(
        filename=name,
        file_type="txt",
        size_bytes=1,
        sha256=uuid.uuid4().hex,
        storage_path="/nowhere",
        status=status,
    )
    db.add(doc)
    db.flush()
    for i, (content, vector) in enumerate(chunks):
        db.add(
            Chunk(document_id=doc.id, chunk_index=i, content=content, embedding=vector, page=i + 1)
        )
    db.commit()
    return doc


def test_vector_match_ranks_first(db):
    add_doc(db, "a.txt", [("about cats", unit(0)), ("about dogs", unit(1))])
    sources = retrieval.retrieve(db, "kitten", unit(0))
    assert sources[0].content == "about cats"
    assert sources[0].n == 1 and sources[0].page == 1
    assert sources[0].vector_similarity > 0.99


def test_keyword_finds_code_that_vector_misses(db):
    add_doc(db, "a.txt", [("Hợp đồng HĐ-2024-0815 ký ngày 1/2", unit(5)), ("khác", unit(1))])
    question = "HĐ-2024-0815 là gì"
    hybrid = retrieval.retrieve(db, question, unit(0))
    assert [s.content for s in hybrid][:1] == ["Hợp đồng HĐ-2024-0815 ký ngày 1/2"]
    # vector-only: best similarity is 0 < MIN_SCORE → nothing found
    assert retrieval.retrieve(db, question, unit(0), mode="vector") == []


def test_not_found_when_nothing_relevant(db):
    add_doc(db, "a.txt", [("thời tiết hôm nay của Pháp là 2 độ", unit(1))])
    # common words ("của", "là", "Pháp") match but don't count as found
    assert retrieval.retrieve(db, "Thủ đô của Pháp là gì", unit(0)) == []
    # a number that does not appear in the documents doesn't either
    assert retrieval.retrieve(db, "Năm 1789 ở Pháp", unit(0)) == []


def test_only_ready_documents_and_top_k(db, settings, monkeypatch):
    monkeypatch.setattr(settings, "top_k", 3)
    add_doc(db, "ready.txt", [(f"chunk {i}", unit(0)) for i in range(5)])
    add_doc(db, "busy.txt", [("processing chunk", unit(0))], status="processing")
    sources = retrieval.retrieve(db, "anything", unit(0))
    assert len(sources) == 3
    assert {s.filename for s in sources} == {"ready.txt"}
    assert [s.n for s in sources] == [1, 2, 3]


def test_rrf_rewards_both_lists(db):
    add_doc(
        db,
        "a.txt",
        [("vector only", unit(0)), ("both code A7 keyword", [0.9] + [0.0] * 766 + [0.43589])],
    )
    sources = retrieval.retrieve(db, "code A7", unit(0))
    assert sources[0].content == "both code A7 keyword"
    assert sources[0].score > sources[1].score


def test_has_ready_documents(db):
    assert not retrieval.has_ready_documents(db)
    add_doc(db, "a.txt", [("x", unit(0))])
    assert retrieval.has_ready_documents(db)


def test_common_words_do_not_push_out_vector_hits(db, settings, monkeypatch):
    monkeypatch.setattr(settings, "top_k", 3)
    # a big document full of common words, semantically unrelated
    add_doc(db, "legacy.docx", [(f"how long is it and how is it {i}", unit(1)) for i in range(10)])
    add_doc(db, "contract.txt", [("Hiệu lực 12 tháng kể từ ngày ký", unit(0))])
    sources = retrieval.retrieve(db, "How long is the contract valid?", unit(0))
    assert sources[0].filename == "contract.txt"
