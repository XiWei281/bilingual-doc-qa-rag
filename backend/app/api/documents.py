import hashlib
import uuid
from pathlib import PurePath

from fastapi import APIRouter, BackgroundTasks, Response, UploadFile, status
from sqlalchemy import select

from app.config import get_settings
from app.db.models import Document
from app.db.session import DbSession
from app.errors import AppError, not_found
from app.schemas import Document as DocumentOut
from app.services import storage
from app.services.ingestion import process_document
from app.services.parsing import SUPPORTED_TYPES

router = APIRouter(prefix="/documents", tags=["documents"])


def _read_checked(upload: UploadFile, max_bytes: int) -> tuple[str, bytes]:
    file_type = PurePath(upload.filename or "").suffix.lower().lstrip(".")
    if file_type not in SUPPORTED_TYPES:
        raise AppError(400, "UNSUPPORTED_FILE_TYPE", "Định dạng file không được hỗ trợ")
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(
            413, "FILE_TOO_LARGE", f"File vượt quá giới hạn {get_settings().max_upload_mb} MB"
        )
    return file_type, data


@router.post("", status_code=status.HTTP_201_CREATED, response_model=list[DocumentOut])
def upload_documents(files: list[UploadFile], db: DbSession, background: BackgroundTasks):
    """Validate every file first, so a request is accepted or rejected as a whole."""
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    checked = []
    seen: set[str] = set()
    for upload in files:
        file_type, data = _read_checked(upload, max_bytes)
        sha = hashlib.sha256(data).hexdigest()
        exists = db.scalar(select(Document.id).where(Document.sha256 == sha))
        if exists or sha in seen:
            raise AppError(409, "DUPLICATE_DOCUMENT", "Tài liệu đã tồn tại")
        seen.add(sha)
        checked.append((upload.filename or f"file.{file_type}", file_type, data, sha))

    documents = []
    for filename, file_type, data, sha in checked:
        doc_id = uuid.uuid4()
        path = storage.save(f"{doc_id}.{file_type}", data)
        doc = Document(
            id=doc_id,
            filename=filename,
            file_type=file_type,
            size_bytes=len(data),
            sha256=sha,
            storage_path=path,
            status="processing",
        )
        db.add(doc)
        documents.append(doc)
    db.commit()
    for doc in documents:
        db.refresh(doc)
        background.add_task(process_document, doc.id)
    return documents


@router.get("", response_model=list[DocumentOut])
def list_documents(db: DbSession):
    return db.scalars(select(Document).order_by(Document.created_at.desc())).all()


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, db: DbSession):
    doc = db.get(Document, document_id)
    if doc is None:
        raise not_found()
    return doc


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, db: DbSession):
    doc = db.get(Document, document_id)
    if doc is None:
        raise not_found()
    path = doc.storage_path
    db.delete(doc)  # chunks go with it (ON DELETE CASCADE)
    db.commit()
    storage.delete(path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
