"""OCR of PDF pages with Gemini (spec 9.1.1)."""

from google.genai import types

from app.config import get_settings
from app.services.gemini import get_client, with_retry

OCR_PROMPT = (
    "Chép lại nguyên văn toàn bộ chữ trên trang này, giữ nguyên tiếng Việt có dấu. "
    "Bảng thì chuyển thành dạng dòng. Chỉ trả về phần chữ, không giải thích. "
    "Nếu trang không có chữ thì trả về chuỗi rỗng."
)


def ocr_page(png: bytes) -> str:
    """Return the full text of a rendered page image."""
    response = with_retry(
        lambda: get_client().models.generate_content(
            model=get_settings().ocr_model,
            contents=[types.Part.from_bytes(data=png, mime_type="image/png"), OCR_PROMPT],
        )
    )
    return response.text or ""
