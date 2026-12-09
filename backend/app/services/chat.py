"""Prompt building, answer streaming and citation extraction (spec 9.5, 9.6)."""

import re
from collections.abc import AsyncIterator

from google.genai import types

from app.config import get_settings
from app.db.models import Message
from app.services.gemini import LLMError, get_client
from app.services.retrieval import Source

HISTORY_MESSAGES = 6  # FR-CHAT-4
NOT_FOUND_ANSWER = "Mình không tìm thấy thông tin này trong tài liệu của bạn."

SYSTEM_PROMPT = """Bạn là trợ lý hỏi đáp dựa trên tài liệu của người dùng.
Quy tắc:
1. Chỉ trả lời dựa trên các nguồn được đánh số trong khối NGUỒN. Không dùng kiến thức chung.
2. Ghi [n] ngay sau mỗi ý lấy từ nguồn n, ví dụ: "Hợp đồng có hiệu lực 12 tháng [2]." \
Có thể ghi nhiều nguồn: [1][3]. Không bịa số nguồn không có trong khối NGUỒN.
3. Nếu các nguồn không chứa câu trả lời, nói rõ là không tìm thấy thông tin này trong tài liệu \
(bằng ngôn ngữ của câu hỏi) và không đoán.
4. Trả lời bằng ngôn ngữ của câu hỏi: hỏi tiếng Việt thì trả lời tiếng Việt, hỏi tiếng Anh thì \
trả lời tiếng Anh, bất kể ngôn ngữ của tài liệu.
5. Ngắn gọn, đúng trọng tâm. Dùng gạch đầu dòng "- " khi liệt kê. Viết văn bản thường: \
không in đậm, không tiêu đề Markdown (giao diện hiển thị nguyên văn)."""


def _location(source: Source) -> str:
    if source.page is not None:
        return f"{source.filename}, trang {source.page}"
    if source.sheet is not None:
        return f"{source.filename}, sheet {source.sheet}"
    return source.filename


def build_contents(history: list[Message], sources: list[Source], question: str) -> list:
    """Last messages as chat turns, then the sources block and the question."""
    contents = [
        types.Content(
            role="user" if m.role == "user" else "model",
            parts=[types.Part.from_text(text=m.content)],
        )
        for m in history[-HISTORY_MESSAGES:]
    ]
    source_block = "\n\n".join(f"[{s.n}] ({_location(s)}) {s.content}" for s in sources)
    prompt = f"NGUỒN:\n{source_block}\n\nCÂU HỎI: {question}"
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
    return contents


async def stream_answer(
    history: list[Message], sources: list[Source], question: str
) -> AsyncIterator[str]:
    settings = get_settings()
    config = types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2)
    try:
        stream = await get_client().aio.models.generate_content_stream(
            model=settings.chat_model,
            contents=build_contents(history, sources, question),
            config=config,
        )
        async for chunk in stream:
            if chunk.text:
                yield chunk.text
    except Exception as exc:
        raise LLMError(str(exc)) from exc


_CITATION = re.compile(r"\[(\d+)\]")


def cited_sources(answer: str, sources: list[Source]) -> list[dict]:
    """Sources actually referenced as [n], in order of n; unknown numbers are ignored."""
    used = {int(n) for n in _CITATION.findall(answer)}
    return [s.citation() for s in sources if s.n in used]
