"""Text extraction per file type (spec 9.1)."""

import io
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

import docx
import openpyxl
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from openpyxl.utils import get_column_letter

from app.config import get_settings
from app.services import ocr
from app.services.gemini import LLMError

SUPPORTED_TYPES = ("pdf", "txt", "md", "docx", "xlsx")
OCR_DPI = 200


class ParseError(Exception):
    """The file cannot be read; the message is shown to the user (Vietnamese)."""


@dataclass
class Section:
    """A run of text that chunks must not cross: a PDF page, an XLSX sheet or a whole file."""

    text: str
    page: int | None = None
    sheet: str | None = None
    ocr: bool = False


@dataclass
class ParseResult:
    sections: list[Section]
    warnings: list[str] = field(default_factory=list)


ProgressFn = Callable[[str | None], None]


def normalize(text: str) -> str:
    """Unicode NFC (Vietnamese diacritics) and collapse extra whitespace."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse(data: bytes, file_type: str, on_progress: ProgressFn | None = None) -> ParseResult:
    on_progress = on_progress or (lambda _msg: None)
    match file_type:
        case "pdf":
            result = _parse_pdf(data, on_progress)
        case "docx":
            result = ParseResult([Section(_parse_docx(data))])
        case "xlsx":
            result = ParseResult(_parse_xlsx(data))
        case "txt" | "md":
            result = ParseResult([Section(_parse_text(data))])
        case _:
            raise ParseError("Định dạng file không được hỗ trợ")
    for section in result.sections:
        section.text = normalize(section.text)
    result.sections = [s for s in result.sections if s.text]
    return result


def _parse_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")  # plain UTF-8, with or without BOM
    except UnicodeDecodeError as exc:
        raise ParseError("File không phải mã hóa UTF-8") from exc


def _parse_docx(data: bytes) -> str:
    document = docx.Document(io.BytesIO(data))
    parts: list[str] = []
    for block in document.iter_inner_content():
        if isinstance(block, docx.table.Table):
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells]
                # merged cells repeat their text; keep each value once per row
                parts.append(" | ".join(dict.fromkeys(c for c in cells if c)))
        else:
            parts.append(block.text)
    return "\n".join(parts)


def _cell_str(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _parse_xlsx(data: bytes) -> list[Section]:
    workbook = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sections: list[Section] = []
    try:
        for sheet in workbook.worksheets:
            rows = sheet.iter_rows(values_only=True)
            header = next(rows, None)
            if header is None:
                continue
            names = [_cell_str(h) or get_column_letter(i + 1) for i, h in enumerate(header)]
            lines = []
            for row in rows:
                pairs = [
                    f"{names[i] if i < len(names) else get_column_letter(i + 1)}: {_cell_str(v)}"
                    for i, v in enumerate(row)
                    if _cell_str(v)
                ]
                if pairs:
                    lines.append("; ".join(pairs))
            if not lines:  # a sheet with only one row: keep it as plain values
                lines = ["; ".join(n for n in names if n)]
            sections.append(Section("\n".join(lines), sheet=sheet.title))
    finally:
        workbook.close()
    return sections


def _image_area_ratio(page: pdfium.PdfPage) -> float:
    width, height = page.get_size()
    page_area = width * height or 1.0
    area = 0.0
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = obj.get_bounds()
        # clip to the page so off-page bleed does not count
        w = max(0.0, min(right, width) - max(left, 0.0))
        h = max(0.0, min(top, height) - max(bottom, 0.0))
        area += w * h
    return min(area / page_area, 1.0)


def _render_png(page: pdfium.PdfPage) -> bytes:
    image = page.render(scale=OCR_DPI / 72).to_pil()
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _parse_pdf(data: bytes, on_progress: ProgressFn) -> ParseResult:
    settings = get_settings()
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ParseError("Không mở được file PDF") from exc

    try:
        texts: list[str] = []
        needs_ocr: list[int] = []
        for index, page in enumerate(pdf):
            text = page.get_textpage().get_text_bounded()
            texts.append(text)
            if (
                len(text.strip()) < settings.ocr_min_chars
                or _image_area_ratio(page) >= settings.ocr_min_image_area
            ):
                needs_ocr.append(index)

        warnings: list[str] = []
        if len(needs_ocr) > settings.max_ocr_pages:
            needs_ocr = needs_ocr[: settings.max_ocr_pages]
            warnings.append(f"Chỉ OCR {settings.max_ocr_pages} trang đầu")

        ocr_done: set[int] = set()
        failed_pages: list[int] = []
        for n, index in enumerate(needs_ocr, start=1):
            on_progress(f"Đang OCR trang {n}/{len(needs_ocr)}")
            try:
                # OCR text replaces the text layer: Gemini reads the whole page.
                texts[index] = ocr.ocr_page(_render_png(pdf[index]))
                ocr_done.add(index)
            except LLMError:
                failed_pages.append(index + 1)
        if failed_pages:
            warnings.append(f"Không OCR được trang {', '.join(map(str, failed_pages))}")
        on_progress(None)
    finally:
        pdf.close()

    sections = [Section(text, page=i + 1, ocr=i in ocr_done) for i, text in enumerate(texts)]
    return ParseResult(sections, warnings)
