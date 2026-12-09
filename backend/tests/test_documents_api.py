from pathlib import Path

from sqlalchemy import func, select

from app.db.models import Chunk, Document
from tests.files import make_docx, make_pdf, make_xlsx

LONG = "Contract HĐ-2024-0815 is signed by both parties on page one of the PDF."


def upload(client, *files):
    return client.post("/api/documents", files=[("files", f) for f in files])


def test_upload_each_type_becomes_ready(client, db):
    files = [
        ("a.pdf", make_pdf([LONG])),
        ("b.txt", "Tài liệu tiếng Việt".encode()),
        ("c.md", b"# Title\n\nSome markdown"),
        ("d.docx", make_docx(["Đoạn văn"])),
        ("e.xlsx", make_xlsx({"S1": [["Mã", "Giá"], ["X1", 10]]})),
    ]
    res = upload(client, *files)
    assert res.status_code == 201
    body = res.json()
    assert [d["status"] for d in body] == ["processing"] * 5
    assert "sha256" not in body[0] and "storage_path" not in body[0]

    # TestClient runs background tasks before returning, so processing is done
    listed = client.get("/api/documents").json()
    assert {d["filename"]: d["status"] for d in listed} == {f: "ready" for f, _ in files}
    assert all(d["chunk_count"] > 0 for d in listed)
    xlsx_chunk = db.scalar(select(Chunk).join(Document).where(Document.filename == "e.xlsx"))
    assert xlsx_chunk.sheet == "S1" and xlsx_chunk.content == "Mã: X1; Giá: 10"
    pdf_chunk = db.scalar(select(Chunk).join(Document).where(Document.filename == "a.pdf"))
    assert pdf_chunk.page == 1 and not pdf_chunk.ocr


def test_unsupported_type_rejected(client):
    res = upload(client, ("photo.png", b"\x89PNG"))
    assert res.status_code == 400
    assert res.json() == {
        "error": {"code": "UNSUPPORTED_FILE_TYPE", "message": "Định dạng file không được hỗ trợ"}
    }


def test_too_large_rejected(client, settings, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    res = upload(client, ("big.txt", b"x" * (1024 * 1024 + 1)))
    assert res.status_code == 413
    assert res.json()["error"] == {
        "code": "FILE_TOO_LARGE",
        "message": "File vượt quá giới hạn 1 MB",
    }


def test_duplicate_rejected(client):
    assert upload(client, ("a.txt", b"same")).status_code == 201
    res = upload(client, ("copy.txt", b"same"))
    assert res.status_code == 409
    assert res.json()["error"]["message"] == "Tài liệu đã tồn tại"
    # duplicates inside one request too
    assert upload(client, ("x.txt", b"new"), ("y.txt", b"new")).status_code == 409


def test_invalid_file_rejects_whole_request(client):
    res = upload(client, ("ok.txt", b"fine"), ("bad.exe", b"MZ"))
    assert res.status_code == 400
    assert client.get("/api/documents").json() == []


def test_empty_file_fails_with_reason(client):
    upload(client, ("blank.txt", b"   \n  "))
    (doc,) = client.get("/api/documents").json()
    assert doc["status"] == "failed"
    assert doc["error"] == "Không trích xuất được văn bản"


def test_scanned_pdf_is_ocred(client, db, fake_gemini):
    upload(client, ("scan.pdf", make_pdf(["", LONG])))
    (doc,) = client.get("/api/documents").json()
    assert doc["status"] == "ready" and doc["progress"] is None
    chunks = db.scalars(select(Chunk).order_by(Chunk.chunk_index)).all()
    assert [(c.page, c.ocr) for c in chunks] == [(1, True), (2, False)]
    assert chunks[0].content == fake_gemini.ocr_text


def test_gemini_failure_marks_failed(client, fake_gemini):
    from google.genai import errors

    fake_gemini.fail_with = errors.ServerError(500, {"error": {"message": "down"}})
    upload(client, ("a.txt", b"some text"))
    (doc,) = client.get("/api/documents").json()
    assert doc["status"] == "failed"
    assert doc["error"] == "Dịch vụ AI đang lỗi, thử lại sau"


def test_get_and_delete(client, db, settings):
    (created,) = upload(client, ("a.txt", b"to be deleted")).json()
    doc_id = created["id"]
    assert client.get(f"/api/documents/{doc_id}").json()["status"] == "ready"
    stored = list(Path(settings.upload_dir).iterdir())
    assert len(stored) == 1

    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    assert client.get("/api/documents").json() == []
    assert db.scalar(select(func.count()).select_from(Chunk)) == 0
    assert not stored[0].exists()


def test_not_found(client):
    missing = "00000000-0000-0000-0000-000000000000"
    for res in (
        client.get(f"/api/documents/{missing}"),
        client.delete(f"/api/documents/{missing}"),
        client.get("/api/documents/not-a-uuid"),
    ):
        assert res.status_code == 404
        assert res.json() == {"error": {"code": "NOT_FOUND", "message": "Không tìm thấy"}}


def test_resume_unfinished_after_restart(client, db):
    from app.services.ingestion import resume_unfinished

    upload(client, ("b.txt", "Tài liệu tiếng Việt".encode()))
    doc = db.scalar(select(Document))
    # simulate a restart mid-processing
    db.query(Chunk).delete()
    doc.status, doc.chunk_count = "processing", 0
    db.commit()

    resume_unfinished()
    db.refresh(doc)
    assert doc.status == "ready" and doc.chunk_count > 0
