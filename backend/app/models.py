"""Relational case model. Money uses fixed-precision Decimal columns, never binary floats."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="policyholder")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ClaimCase(Base):
    __tablename__ = "claim_cases"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    claim_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    patient_label: Mapped[str] = mapped_column(String(120), default="Policyholder")
    insurer_name: Mapped[str] = mapped_column(String(180), default="Insurer not specified")
    policy_number_masked: Mapped[str] = mapped_column(String(80), default="Not provided")
    hospital_label: Mapped[str] = mapped_column(String(180), default="Hospital not specified")
    claim_type: Mapped[str] = mapped_column(String(30), default="reimbursement")
    status: Mapped[str] = mapped_column(String(40), default="documents_pending", index=True)
    policy_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    admission_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    discharge_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    hospital_days: Mapped[int] = mapped_column(Integer, default=1)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    submitted_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    sum_insured: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    remaining_sum_insured: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    deductible: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    copay_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), default=Decimal("0.0000"))
    aggregate_sublimit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    room_rent_limit_per_day: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    policy_terms_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    estimate_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    estimated_payable: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    estimated_customer_liability: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    actual_payable: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    ai_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ai_note_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    demo_case: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(80), unique=True)
    doc_type: Mapped[str] = mapped_column(String(40))
    mime_type: Mapped[str] = mapped_column(String(100))
    checksum_sha256: Mapped[str] = mapped_column(String(64), index=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    parse_status: Mapped[str] = mapped_column(String(30), default="queued")
    extraction_method: Mapped[str] = mapped_column(String(80), default="native_text")
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    parse_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ExtractedFact(Base):
    __tablename__ = "extracted_facts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    field_name: Mapped[str] = mapped_column(String(100))
    field_value: Mapped[str] = mapped_column(Text)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.5"))
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    evidence_text: Mapped[str] = mapped_column(Text)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class PolicyClause(Base):
    __tablename__ = "policy_clauses"
    __table_args__ = (UniqueConstraint("document_id", "page_number", "section_ref", name="uq_clause_source"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(220))
    body: Mapped[str] = mapped_column(Text)
    clause_type: Mapped[str] = mapped_column(String(40), default="general")
    section_ref: Mapped[str] = mapped_column(String(100), default="")
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    source_excerpt: Mapped[str] = mapped_column(Text)
    extraction_confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.7"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class BillLine(Base):
    __tablename__ = "bill_lines"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(String(300))
    category: Mapped[str] = mapped_column(String(50), default="other")
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    evidence_text: Mapped[str] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(String(24), default="needs_review", index=True)
    suggested_status: Mapped[str] = mapped_column(String(24), default="human_review")
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class RuleEvaluation(Base):
    __tablename__ = "rule_evaluations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    bill_line_id: Mapped[str] = mapped_column(ForeignKey("bill_lines.id", ondelete="CASCADE"), index=True)
    outcome: Mapped[str] = mapped_column(String(40))
    rationale: Mapped[str] = mapped_column(Text)
    matched_clause_id: Mapped[str | None] = mapped_column(ForeignKey("policy_clauses.id"), nullable=True)
    retrieval_score: Mapped[Decimal] = mapped_column(Numeric(7, 4), default=Decimal("0"))
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    entry_type: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(180))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    before_value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    after_value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    explanation: Mapped[str] = mapped_column(Text)
    source_ref: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Settlement(Base):
    __tablename__ = "settlements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    claimed_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    approved_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    statement_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class SettlementLine(Base):
    __tablename__ = "settlement_lines"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    settlement_id: Mapped[str] = mapped_column(ForeignKey("settlements.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(220))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    reason_text: Mapped[str] = mapped_column(Text, default="")
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    matched_clause_id: Mapped[str | None] = mapped_column(ForeignKey("policy_clauses.id"), nullable=True)
    evidence_status: Mapped[str] = mapped_column(String(30), default="unresolved")


class Discrepancy(Base):
    __tablename__ = "discrepancies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(220))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    classification: Mapped[str] = mapped_column(String(40))
    explanation: Mapped[str] = mapped_column(Text)
    evidence_refs: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class GrievanceDraft(Base):
    __tablename__ = "grievance_drafts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("claim_cases.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    summary: Mapped[str] = mapped_column(String(240))
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
