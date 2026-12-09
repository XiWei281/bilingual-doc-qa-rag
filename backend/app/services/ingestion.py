"""Background processing of an uploaded document: parse → chunk → embed → store (FR-DOC-4)."""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db.models import Chunk, Document
from app.db.session import SessionLocal
from app.services import embedding, parsing, storage
from app.services.chunking import chunk_text
from app.services.gemini import LLMError

log = logging.getLogger(__name__)

NO_TEXT = "Không trích xuất được văn bản"
LLM_FAILED = "Dịch vụ AI đang lỗi, thử lại sau"
UNREADABLE = "Không đọc được file"


def _set_progress(document_id: uuid.UUID, message: str | None) -> None:
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.progress = message
            db.commit()


def process_document(document_id: uuid.UUID) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if doc is None:  # deleted before processing started
            return
        try:
            result = parsing.parse(
                storage.open(doc.storage_path),
                doc.file_type,
                on_progress=lambda msg: _set_progress(document_id, msg),
            )
            pieces = [
                (section, text)
                for section in result.sections
                for text in chunk_text(section.text, settings.chunk_size, settings.chunk_overlap)
            ]
            if not pieces:
                raise parsing.ParseError(NO_TEXT)
            vectors = embedding.embed_documents([text for _, text in pieces])
            db.refresh(doc)
            db.add_all(
                Chunk(
                    document_id=document_id,
                    chunk_index=i,
                    content=text,
                    page=section.page,
                    sheet=section.sheet,
                    ocr=section.ocr,
                    embedding=vector,
                )
                for i, ((section, text), vector) in enumerate(zip(pieces, vectors, strict=True))
            )
            doc.status = "ready"
            doc.chunk_count = len(pieces)
            doc.warning = "; ".join(result.warnings) or None
            doc.progress = None
            db.commit()
        except Exception as exc:
            db.rollback()
            if isinstance(exc, parsing.ParseError):
                reason = str(exc)
            elif isinstance(exc, LLMError):
                log.warning("Gemini failed for document %s: %s", document_id, exc)
                reason = LLM_FAILED
            else:
                log.exception("Processing document %s failed", document_id)
                reason = UNREADABLE
            _mark_failed(db, document_id, reason)


def _mark_failed(db, document_id: uuid.UUID, reason: str) -> None:
    try:
        doc = db.get(Document, document_id)
        if doc is not None:  # may have been deleted meanwhile
            doc.status, doc.error, doc.progress = "failed", reason, None
            db.commit()
    except SQLAlchemyError:
        log.exception("Could not mark document %s as failed", document_id)


def resume_unfinished() -> None:
    """Reprocess documents left in `processing` by a backend restart (chunks are written in
    one commit at the end, so an interrupted run left none behind)."""
    with SessionLocal() as db:
        ids = list(db.scalars(select(Document.id).where(Document.status == "processing")))
    for document_id in ids:
        log.info("Resuming document %s after restart", document_id)
        process_document(document_id)
