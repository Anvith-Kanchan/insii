"""Document parsing with source-page preservation and a conservative OCR fallback."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import pymupdf
from docx import Document as DocxDocument


@dataclass
class ParsedDocument:
    pages: list[str]
    method: str
    warnings: list[str]

    @property
    def text(self) -> str:
        return "\n\n".join(f"[Page {i + 1}]\n{text}" for i, text in enumerate(self.pages))


def parse_file(filename: str, raw: bytes, max_pages: int = 120) -> ParsedDocument:
    suffix = Path(filename).suffix.lower()
    warnings: list[str] = []
    if suffix == ".pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("The uploaded file does not have a valid PDF signature")
        try:
            doc = pymupdf.open(stream=raw, filetype="pdf")
        except Exception as exc:
            raise ValueError("PDF could not be opened; it may be malformed or password protected") from exc
        if doc.is_encrypted:
            doc.close()
            raise ValueError("Password-protected PDFs are not supported. Upload an unlocked copy.")
        if len(doc) > max_pages:
            doc.close()
            raise ValueError(f"Document has {len(doc)} pages; the limit is {max_pages}")
        pages: list[str] = []
        methods: set[str] = set()
        for page in doc:
            text = page.get_text("text", sort=True).strip()
            if len(re.sub(r"\s+", "", text)) < 30:
                try:
                    textpage = page.get_textpage_ocr(language="eng", dpi=180, full=True)
                    ocr_text = page.get_text("text", textpage=textpage, sort=True).strip()
                    if len(ocr_text) > len(text):
                        text = ocr_text
                        methods.add("ocr_tesseract")
                except Exception:
                    warnings.append(f"Page {page.number + 1}: no usable native text and OCR was unavailable or failed")
            else:
                methods.add("native_pdf_text")
            # Table detection is a best-effort supplement; extraction remains page-cited text.
            try:
                tables = page.find_tables()
                for table in tables.tables:
                    extracted = table.extract()
                    for row in extracted:
                        row_text = " | ".join(str(cell or "").strip() for cell in row)
                        if row_text.strip(" |") and row_text not in text:
                            text += "\n" + row_text
            except Exception:
                pass
            pages.append(text)
        doc.close()
        method = "+".join(sorted(methods)) if methods else "native_pdf_text"
        return ParsedDocument(pages, method, warnings)

    if suffix == ".docx":
        if not zipfile.is_zipfile(io.BytesIO(raw)):
            raise ValueError("The uploaded file is not a valid DOCX package")
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                infos = archive.infolist()
                expanded = sum(info.file_size for info in infos)
                if len(infos) > 300 or expanded > 80 * 1024 * 1024:
                    raise ValueError("DOCX package exceeds safe archive limits")
            doc = DocxDocument(io.BytesIO(raw))
            chunks = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                chunks.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows)
            return ParsedDocument(["\n".join(chunks)], "docx_paragraphs_and_tables", [])
        except Exception as exc:
            raise ValueError("DOCX could not be parsed") from exc

    if suffix == ".txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Text files must be UTF-8 encoded") from exc
        return ParsedDocument([text], "plain_text", [])

    raise ValueError("Unsupported file type. Upload a PDF, DOCX or UTF-8 TXT document.")


_MONEY = r"(?:₹|Rs\.?\s*|INR\s*)?([\d,]+(?:\.\d{1,2})?)"
_LINE_AMOUNT_RE = re.compile(rf"^(?P<label>.+?)\s+(?:{_MONEY})\s*$", re.IGNORECASE)


def parse_money(value: str) -> Decimal | None:
    cleaned = value.replace(",", "").strip()
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except Exception:
        return None


def classify_charge(description: str) -> str:
    text = description.lower()
    rules = [
        ("room_rent", ("room rent", "bed charge", "ward charge", "private room")),
        ("icu", ("icu", "intensive care")),
        ("non_medical", ("attendant meal", "personal comfort", "toiletries", "telephone", "guest food")),
        ("consumables", ("consumable", "surgical item", "disposable")),
        ("pharmacy", ("pharmacy", "medicine", "drug")),
        ("diagnostics", ("diagnostic", "laboratory", "lab test", "x-ray", "mri", "ct scan", "pathology")),
        ("professional_fees", ("surgeon", "anaesthetist", "anesthetist", "doctor fee", "consultation")),
        ("procedure", ("procedure", "operation", "surgery", "ot charge")),
    ]
    for category, terms in rules:
        if any(term in text for term in terms):
            return category
    return "other"


def extract_bill_lines(pages: list[str]) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    skip = ("subtotal", "sub total", "grand total", "total amount", "amount due", "discount", "tax", "gst")
    for page_index, page_text in enumerate(pages, start=1):
        for raw_line in page_text.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip(" |\t")
            if len(line) < 4 or any(word in line.lower() for word in skip):
                continue
            match = re.match(rf"^(?P<label>.+?)(?:\s+\|\s*|\s+)\s*(?:₹|Rs\.?\s*|INR\s*)?(?P<amount>[\d,]+\.\d{{2}})\s*$", line, re.I)
            if not match:
                continue
            label = re.sub(r"\s+", " ", match.group("label")).strip(" -:|")
            amount = parse_money(match.group("amount"))
            if amount is None or amount <= 0 or not label or len(label) < 3:
                continue
            key = (label.lower(), str(amount))
            if key in seen:
                continue
            seen.add(key)
            lines.append({
                "description": label[:300],
                "amount": amount,
                "category": classify_charge(label),
                "page_number": page_index,
                "evidence_text": line[:1000],
            })
    return lines[:500]


def clause_type_for(text: str) -> str:
    t = text.lower()
    if any(x in t for x in ("not covered", "excluded", "exclusion", "non-payable", "non payable")):
        return "exclusion"
    if any(x in t for x in ("sub-limit", "sublimit", "room rent limit", "maximum of", "capped at", "per day limit")):
        return "limit"
    if any(x in t for x in ("co-payment", "copayment", "co pay", "deductible")):
        return "cost_sharing"
    if any(x in t for x in ("waiting period", "pre-existing", "pre existing")):
        return "waiting_period"
    if any(x in t for x in ("covered expenses", "in-patient", "inpatient", "hospitalisation")):
        return "coverage"
    if any(x in t for x in ("pre-hospitalisation", "post-hospitalisation")):
        return "benefit"
    return "general"


def extract_policy_clauses(pages: list[str]) -> list[dict[str, Any]]:
    clauses: list[dict[str, Any]] = []
    for page_index, text in enumerate(pages, start=1):
        # Keep sections and nearby paragraphs together. Split by blank lines and heading-like lines.
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if len(b.strip()) >= 35]
        if len(blocks) <= 1:
            lines = [x.strip() for x in text.splitlines() if len(x.strip()) >= 35]
            blocks = lines
        for block in blocks:
            clean = re.sub(r"\s+", " ", block).strip()
            if len(clean) < 35:
                continue
            first = clean.split(".")[0].strip()
            title = first[:120] if len(first) <= 120 else clean[:90] + "…"
            # If the paragraph begins with a numbered section, preserve that reference.
            sec_match = re.match(r"^(?:SECTION\s*)?([0-9]+(?:\.[0-9]+)*)\s*[-–:.)]", clean, re.I)
            section_ref = sec_match.group(1) if sec_match else f"p{page_index}-c{len(clauses)+1}"
            clauses.append({
                "title": title[:220], "body": clean[:8000],
                "clause_type": clause_type_for(clean), "section_ref": section_ref,
                "page_number": page_index, "source_excerpt": clean[:1200],
            })
    return clauses[:300]


def extract_facts(pages: list[str]) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    patterns = [
        ("sum_insured", re.compile(r"(?<!remaining )(?:sum insured|coverage amount)\s*[:|-]\s*(?:₹|Rs\.?\s*)?(\d[\d,]*(?:\.\d{1,2})?)", re.I)),
        ("remaining_sum_insured", re.compile(r"(?:remaining sum insured|available balance)\s*[:|-]\s*(?:₹|Rs\.?\s*)?(\d[\d,]*(?:\.\d{1,2})?)", re.I)),
        ("copay_rate", re.compile(r"(?:co[- ]?pay(?:ment)?|copay)\s*[:|-]\s*(\d{1,2}(?:\.\d+)?)\s*%", re.I)),
        ("room_rent_limit_per_day", re.compile(r"(?:room rent limit|room rent capped at)\s*[:|-]\s*(?:₹|Rs\.?\s*)?(\d[\d,]*(?:\.\d{1,2})?)\s*(?:per day|/day)", re.I)),
        ("deductible", re.compile(r"(?:deductible)\s*[:|-]\s*(?:₹|Rs\.?\s*)?(\d[\d,]*(?:\.\d{1,2})?)", re.I)),
    ]
    for page_index, text in enumerate(pages, start=1):
        for field, pattern in patterns:
            for match in pattern.finditer(text):
                value = match.group(1)
                confidence = Decimal("0.88") if field != "copay_rate" else Decimal("0.80")
                facts.append({"field_name": field, "field_value": value, "confidence": confidence,
                              "page_number": page_index, "evidence_text": text[max(0, match.start()-100):match.end()+100].strip()})
    unique: dict[tuple[str, str, int], dict[str, Any]] = {}
    for fact in facts:
        key = (fact["field_name"], fact["field_value"], fact["page_number"])
        unique.setdefault(key, fact)
    return list(unique.values())[:200]


def parse_settlement(pages: list[str]) -> dict[str, Any]:
    full_text = "\n".join(pages)
    def find_amount(labels: tuple[str, ...]) -> Decimal | None:
        for label in labels:
            match = re.search(rf"{label}\s*[:|-]?\s*(?:₹|Rs\.?\s*|INR\s*)?([\d,]+(?:\.\d{{1,2}})?)", full_text, re.I)
            if match:
                return parse_money(match.group(1))
        return None
    claimed = find_amount(("total (?:amount )?claimed", "claim amount", "gross claim"))
    payable = find_amount(("net approved amount", "approved amount", "amount payable", "net payable", "settled amount"))
    detail_lines: list[dict[str, Any]] = []
    for page_index, text in enumerate(pages, start=1):
        for raw in text.splitlines():
            line = re.sub(r"\s+", " ", raw).strip(" |")
            match = re.match(r"^(?P<label>.+?)(?:\s+\|\s*|\s+)(?:₹|Rs\.?\s*|INR\s*)?(?P<amount>[\d,]+\.\d{2})\s*$", line, re.I)
            if not match:
                continue
            label = match.group("label").strip(" :|-|")
            if any(term in label.lower() for term in ("claimed", "approved", "payable", "gross claim", "net amount", "settlement paid")):
                continue
            amount = parse_money(match.group("amount"))
            if amount is not None and amount > 0:
                detail_lines.append({"label": label[:220], "amount": amount,
                                     "reason_text": label, "page_number": page_index})
    return {"claimed_amount": claimed, "approved_amount": payable, "lines": detail_lines[:150]}
