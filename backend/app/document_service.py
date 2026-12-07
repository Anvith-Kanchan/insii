"""Safe upload boundary, parsing orchestration and provenance persistence."""
from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from sqlalchemy.orm import Session

from .config import settings
from .extraction import parse_file, extract_bill_lines, extract_policy_clauses, extract_facts, parse_settlement
from .models import (BillLine, ClaimCase, Document, ExtractedFact, PolicyClause,
                     Settlement, SettlementLine, TimelineEvent)
from .rules import invalidate_estimate
from .retrieval import index_clause

ALLOWED_DOC_TYPES = {"policy", "itemized_bill", "discharge_summary", "preauth", "claim_form", "settlement", "insurer_letter", "other"}
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def _safe_filename(name: str) -> str:
    name = Path(name or "document").name
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return name[:200] or "document"


def create_document(db: Session, case: ClaimCase, user_id: str, filename: str, content: bytes, doc_type: str) -> Document:
    if doc_type not in ALLOWED_DOC_TYPES:
        raise ValueError("Select a valid document category")
    if not content:
        raise ValueError("The uploaded document is empty")
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise ValueError(f"File exceeds the {settings.max_upload_mb} MB upload limit")
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX and UTF-8 TXT files are accepted")
    checksum = hashlib.sha256(content).hexdigest()
    duplicate = db.query(Document).filter(Document.case_id == case.id, Document.checksum_sha256 == checksum).first()
    if duplicate:
        raise ValueError("This exact document has already been uploaded to this claim")

    parsed = parse_file(filename, content, settings.max_pdf_pages)
    stored_name = f"{uuid.uuid4().hex}{extension}"
    folder = settings.storage_dir / case.id
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / stored_name
    destination.write_bytes(content)

    doc = Document(case_id=case.id, uploaded_by=user_id, original_filename=_safe_filename(filename),
                   stored_filename=stored_name, doc_type=doc_type,
                   mime_type={".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".txt": "text/plain"}[extension],
                   checksum_sha256=checksum, size_bytes=len(content), page_count=len(parsed.pages),
                   parse_status="parsed" if parsed.text.strip() else "needs_ocr",
                   extraction_method=parsed.method, extracted_text=parsed.text[:2_000_000],
                   parse_error="; ".join(parsed.warnings)[:500] if parsed.warnings else None)
    db.add(doc)
    db.flush()

    for fact in extract_facts(parsed.pages):
        db.add(ExtractedFact(case_id=case.id, document_id=doc.id, **fact))

    if doc_type == "policy":
        for clause_data in extract_policy_clauses(parsed.pages):
            clause = PolicyClause(case_id=case.id, document_id=doc.id, **clause_data)
            db.add(clause)
            db.flush()
            index_clause(db, clause)
    elif doc_type == "itemized_bill":
        lines = extract_bill_lines(parsed.pages)
        for item in lines:
            db.add(BillLine(case_id=case.id, document_id=doc.id, **item))
        if lines:
            case.submitted_amount = sum((item["amount"] for item in lines), start=0)
    elif doc_type == "settlement":
        parsed_settlement = parse_settlement(parsed.pages)
        settlement = Settlement(case_id=case.id, document_id=doc.id,
                                claimed_amount=parsed_settlement["claimed_amount"],
                                approved_amount=parsed_settlement["approved_amount"])
        db.add(settlement)
        db.flush()
        for item in parsed_settlement["lines"]:
            db.add(SettlementLine(settlement_id=settlement.id, **item))
    db.add(TimelineEvent(case_id=case.id, actor_id=user_id, action="document_uploaded",
                         summary=f"Uploaded {doc.doc_type.replace('_', ' ')} document",
                         detail=f"{doc.original_filename}; {doc.page_count} page(s); extraction: {doc.extraction_method}"))
    if doc.doc_type in {"policy", "itemized_bill"}:
        case.status = "documents_ready"
    db.flush()
    return doc


def delete_document_file(case_id: str, stored_filename: str) -> None:
    path = settings.storage_dir / case_id / stored_filename
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # Deletion is best-effort at the filesystem boundary; the audit event should capture it.
        pass
