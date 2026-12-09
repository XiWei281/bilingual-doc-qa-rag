import json
import logging
import uuid

from fastapi import APIRouter, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from app.db.models import Conversation, Document, Message
from app.db.session import DbSession, SessionLocal
from app.errors import AppError, not_found
from app.schemas import Conversation as ConversationOut
from app.schemas import ConversationCreate, ConversationDetail, ConversationRename, MessageCreate
from app.services import chat, embedding, retrieval
from app.services.gemini import LLMError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/conversations", tags=["conversations"])

DEFAULT_TITLE = "Cuộc hội thoại mới"
TITLE_LENGTH = 60  # FR-CONV-2
MAX_QUESTION = 2000

NO_DOCUMENTS = ("NO_DOCUMENTS", "Bạn chưa có tài liệu nào sẵn sàng")
LLM_ERROR = ("LLM_ERROR", "Dịch vụ AI đang lỗi, thử lại sau")


def _get_conversation(db, conversation_id: uuid.UUID) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise not_found()
    return conversation


@router.get("", response_model=list[ConversationOut])
def list_conversations(db: DbSession):
    return db.scalars(select(Conversation).order_by(Conversation.updated_at.desc())).all()


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ConversationOut)
def create_conversation(db: DbSession, body: ConversationCreate | None = None):
    title = (body.title or "").strip() if body else ""
    conversation = Conversation(title=title[:TITLE_LENGTH] or DEFAULT_TITLE)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: uuid.UUID, db: DbSession):
    conversation = _get_conversation(db, conversation_id)
    detail = ConversationDetail.model_validate(conversation)
    # Mark citations whose document is gone (FR-CITE-5).
    cited = {c["document_id"] for m in detail.messages for c in (m.citations or [])}
    existing = {
        str(i)
        for i in db.scalars(
            select(Document.id).where(Document.id.in_([uuid.UUID(c) for c in cited]))
        )
    }
    for message in detail.messages:
        for citation in message.citations or []:
            citation["document_deleted"] = citation["document_id"] not in existing
    return detail


@router.patch("/{conversation_id}", response_model=ConversationOut)
def rename_conversation(conversation_id: uuid.UUID, body: ConversationRename, db: DbSession):
    conversation = _get_conversation(db, conversation_id)
    title = body.title.strip()
    if not title:
        raise AppError(422, "INVALID_TITLE", "Tiêu đề không hợp lệ")
    conversation.title = title[:200]
    db.commit()
    db.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: uuid.UUID, db: DbSession):
    db.delete(_get_conversation(db, conversation_id))  # messages cascade
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/{conversation_id}/messages")
def send_message(conversation_id: uuid.UUID, body: MessageCreate, db: DbSession):
    question = body.content.strip()
    if not question or len(question) > MAX_QUESTION:
        raise AppError(422, "INVALID_QUESTION", "Câu hỏi không hợp lệ")
    conversation = _get_conversation(db, conversation_id)
    history = list(conversation.messages)
    if not history and conversation.title == DEFAULT_TITLE:
        conversation.title = question[:TITLE_LENGTH]
    conversation.updated_at = func.now()
    db.add(Message(conversation_id=conversation_id, role="user", content=question))
    db.commit()
    return StreamingResponse(
        _answer_events(conversation_id, history, question),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _save_answer(conversation_id: uuid.UUID, content: str, citations: list[dict]) -> uuid.UUID:
    with SessionLocal() as db:
        message = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            citations=citations,
        )
        db.add(message)
        conversation = db.get(Conversation, conversation_id)
        if conversation is not None:
            conversation.updated_at = func.now()
        db.commit()
        return message.id


async def _answer_events(conversation_id: uuid.UUID, history: list[Message], question: str):
    with SessionLocal() as db:
        if not retrieval.has_ready_documents(db):  # FR-CHAT-6: no LLM call
            code, message = NO_DOCUMENTS
            yield _sse("error", {"code": code, "message": message})
            return
        try:
            vector = await run_in_threadpool(embedding.embed_query, question)
        except LLMError:
            log.warning("Embedding the question failed", exc_info=True)
            code, message = LLM_ERROR
            yield _sse("error", {"code": code, "message": message})
            return
        sources = retrieval.retrieve(db, question, vector)

    yield _sse("sources", {"sources": [s.citation() for s in sources]})

    if not sources:  # FR-CHAT-7: fixed answer, no LLM call
        message_id = _save_answer(conversation_id, chat.NOT_FOUND_ANSWER, [])
        yield _sse("token", {"text": chat.NOT_FOUND_ANSWER})
        yield _sse("done", {"message_id": str(message_id), "citations": []})
        return

    parts: list[str] = []
    saved = False
    try:
        async for piece in chat.stream_answer(history, sources, question):
            parts.append(piece)
            yield _sse("token", {"text": piece})
        answer = "".join(parts)
        citations = chat.cited_sources(answer, sources)
        message_id = _save_answer(conversation_id, answer, citations)
        saved = True
        yield _sse("done", {"message_id": str(message_id), "citations": citations})
    except LLMError:
        log.warning("Chat generation failed", exc_info=True)
        code, message = LLM_ERROR
        yield _sse("error", {"code": code, "message": message})
    finally:
        # Stopped by the user (client disconnect) or failed midway: keep what we have
        # (FR-CHAT-8, spec section 10).
        if not saved and parts:
            answer = "".join(parts)
            _save_answer(conversation_id, answer, chat.cited_sources(answer, sources))
