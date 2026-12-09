import pytest

from app.services.gemini import LLMError
from app.services.parsing import ParseError, normalize, parse
from tests.files import make_docx, make_pdf, make_xlsx

LONG = "This page has a normal text layer with plenty of characters on it."


def test_normalize_nfc_and_whitespace():
    decomposed = "Tiếng Việt"  # "Tiếng Việt" in NFD
    assert normalize(f"  {decomposed}\t\t ok \n\n\n\nnext ") == "Tiếng Việt ok\n\nnext"


def test_txt_and_md_utf8_with_or_without_bom():
    text = "Hợp đồng HĐ-2024-0815"
    assert parse(text.encode(), "txt").sections[0].text == text
    assert parse(b"\xef\xbb\xbf" + text.encode(), "md").sections[0].text == text


def test_txt_not_utf8_fails():
    with pytest.raises(ParseError):
        parse("Tiếng Việt".encode("utf-16"), "txt")


def test_docx_paragraphs_and_tables_in_order():
    data = make_docx(["Mở đầu", "Đoạn hai"], table=[["Mã", "Tên"], ["A1", "Bút"]])
    (section,) = parse(data, "docx").sections
    assert section.text == "Mở đầu\nĐoạn hai\nMã | Tên\nA1 | Bút"
    assert section.page is None and section.sheet is None


def test_xlsx_rows_use_header_names_per_sheet():
    data = make_xlsx(
        {
            "Nhân sự": [["Tên", "Tuổi", None], ["An", 30, "ghi chú"], [None, None, None]],
            "Trống": [],
        }
    )
    sections = parse(data, "xlsx").sections
    assert len(sections) == 1
    assert sections[0].sheet == "Nhân sự"
    assert sections[0].text == "Tên: An; Tuổi: 30; C: ghi chú"


def test_pdf_text_layer_by_page_without_ocr(fake_gemini):
    sections = parse(make_pdf([LONG, LONG + " two"]), "pdf").sections
    assert [(s.page, s.ocr) for s in sections] == [(1, False), (2, False)]
    assert sections[1].text.endswith("two")
    assert fake_gemini.generate_calls == 0


def test_pdf_scanned_or_image_pages_are_ocred(fake_gemini):
    progress = []
    pdf = make_pdf([LONG, "tiny", LONG], image_pages=frozenset({2}))
    result = parse(pdf, "pdf", on_progress=progress.append)
    assert [(s.page, s.ocr) for s in result.sections] == [(1, False), (2, True), (3, True)]
    # OCR text replaces the page's text layer
    assert result.sections[2].text == fake_gemini.ocr_text
    assert progress == ["Đang OCR trang 1/2", "Đang OCR trang 2/2", None]
    assert result.warnings == []


def test_pdf_ocr_page_limit(fake_gemini, settings, monkeypatch):
    monkeypatch.setattr(settings, "max_ocr_pages", 1)
    result = parse(make_pdf(["a", "b", "c"]), "pdf")
    assert fake_gemini.generate_calls == 1
    assert result.warnings == ["Chỉ OCR 1 trang đầu"]
    assert [s.page for s in result.sections if s.ocr] == [1]


def test_pdf_ocr_failure_skips_page_with_warning(fake_gemini, monkeypatch):
    from app.services import ocr

    def boom(_png):
        raise LLMError("quota")

    monkeypatch.setattr(ocr, "ocr_page", boom)
    result = parse(make_pdf([LONG, "scan"]), "pdf")
    assert result.warnings == ["Không OCR được trang 2"]
    assert all(not s.ocr for s in result.sections)


def test_broken_pdf():
    with pytest.raises(ParseError):
        parse(b"not a pdf", "pdf")
