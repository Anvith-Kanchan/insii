from __future__ import annotations

import io
import shutil

import pytest
import pymupdf
from PIL import Image, ImageDraw, ImageFont

from app.extraction import extract_facts, parse_file, parse_settlement


def test_text_pdf_extraction_preserves_page_numbers():
    output = io.BytesIO()
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "SUM INSURED: Rs 250000.00\nCo-payment: 10%", fontsize=14)
    doc.save(output)
    doc.close()
    parsed = parse_file("policy.pdf", output.getvalue())
    assert parsed.pages and "SUM INSURED" in parsed.pages[0]
    assert parsed.method == "native_pdf_text"
    facts = extract_facts(parsed.pages)
    assert any(f["field_name"] == "sum_insured" and f["field_value"] == "250000.00" for f in facts)


def test_scanned_pdf_uses_ocr_when_tesseract_is_available():
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract is not installed in this environment")
    image = Image.new("RGB", (1400, 400), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 52)
    except OSError:
        font = ImageFont.load_default()
    draw.text((40, 100), "ROOM RENT LIMIT Rs 5000.00 PER DAY", fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=700, height=200)
    page.insert_image(page.rect, stream=buffer.getvalue())
    output = io.BytesIO()
    doc.save(output)
    doc.close()
    parsed = parse_file("scanned-policy.pdf", output.getvalue())
    assert "ROOM RENT LIMIT" in parsed.pages[0].upper()
    assert "ocr_tesseract" in parsed.method


def test_invalid_docx_is_rejected():
    with pytest.raises(ValueError, match="valid DOCX"):
        parse_file("policy.docx", b"not a word document")


def test_settlement_parser_ignores_net_paid_total_line():
    parsed = parse_settlement(["Total amount claimed: 10,000.00\nNet approved amount: 8,000.00\nAdjustment 2,000.00\nSettlement paid by insurer: 8,000.00"])
    assert parsed["claimed_amount"] is not None
    assert parsed["approved_amount"] is not None
    assert [row["label"] for row in parsed["lines"]] == ["Adjustment"]
