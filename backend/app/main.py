"""Insii web application: evidence-first claim review, settlement reconciliation and grievance drafting."""
from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session
import httpx
from starlette.middleware.sessions import SessionMiddleware

from .ai_assist import AIUnavailable, ai_is_configured, draft_explanation
from .config import settings
from .database import SessionLocal, engine, get_db, init_database
from .document_service import create_document
from .models import (BillLine, ClaimCase, Discrepancy, Document, ExtractedFact, GrievanceDraft,
                     LedgerEntry, PolicyClause, RuleEvaluation, Settlement, SettlementLine,
                     TimelineEvent, User)
from .retrieval import remove_document_index, search_clauses
from .rules import (calculate_estimate, invalidate_estimate, mark_grievance_stale, money,
                    reconcile_settlement, run_coverage_analysis)
from .security import csrf_token, get_case_for_user, hash_password, require_user, verify_password
from .rate_limits import enforce_rate_limit, reset_rate_limit
from .demo import seed_demo


BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.app_env == "production":
        if len(settings.secret_key) < 32 or settings.secret_key == "dev-only-change-this-before-deploying":
            raise RuntimeError("Production requires APP_SECRET_KEY with at least 32 characters")
        if not settings.session_https_only:
            raise RuntimeError("Production requires SESSION_HTTPS_ONLY=true")
        if settings.seed_demo:
            raise RuntimeError("Demo accounts must be disabled in production (SEED_DEMO=false)")
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    init_database()
    with SessionLocal() as db:
        seed_demo(db)
    yield


app = FastAPI(title="Insii | Health Insurance Claim Intelligence", version="0.2.0",
              description="Evidence-backed claim review and settlement reconciliation.",
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, session_cookie="insii_session",
                   same_site="lax", https_only=settings.session_https_only, max_age=60 * 60 * 8)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    if request.url.path.startswith("/documents/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


async def csrf_guard(request: Request) -> None:
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    expected = request.session.get("csrf")
    submitted = request.headers.get("x-csrf-token")
    if not submitted:
        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            submitted = ""
        else:
            try:
                form = await request.form()
                submitted = str(form.get("csrf_token", ""))
            except Exception:
                submitted = ""
    if not expected or not submitted or not secrets.compare_digest(expected, submitted):
        raise HTTPException(status_code=403, detail="CSRF token validation failed. Refresh the page and retry.")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    return require_user(request, db)


def _template(request: Request, name: str, user: User | None = None, **context):
    messages = request.session.pop("messages", [])
    payload = {"request": request, "user": user, "csrf": csrf_token(request),
               "messages": messages, "ai_configured": ai_is_configured(),
               "app_name": settings.app_name, "demo_enabled": settings.seed_demo, **context}
    return templates.TemplateResponse(request, name, payload)


def flash(request: Request, kind: str, message: str) -> None:
    messages = request.session.get("messages", [])
    messages.append({"kind": kind, "message": message})
    request.session["messages"] = messages[-5:]


def go(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def case_or_404(db: Session, case_id: str, user: User) -> ClaimCase:
    return get_case_for_user(db, case_id, user)


def case_context(db: Session, case: ClaimCase) -> dict:
    documents = db.query(Document).filter(Document.case_id == case.id).order_by(Document.created_at.desc()).all()
    lines = db.query(BillLine).filter(BillLine.case_id == case.id).order_by(BillLine.created_at).all()
    clauses = db.query(PolicyClause).filter(PolicyClause.case_id == case.id).order_by(PolicyClause.page_number, PolicyClause.section_ref).all()
    facts = db.query(ExtractedFact).filter(ExtractedFact.case_id == case.id).order_by(ExtractedFact.created_at.desc()).all()
    timeline = db.query(TimelineEvent).filter(TimelineEvent.case_id == case.id).order_by(TimelineEvent.created_at.desc()).limit(12).all()
    discrepancies = db.query(Discrepancy).filter(Discrepancy.case_id == case.id).order_by(Discrepancy.created_at.desc()).all()
    evaluations = db.query(RuleEvaluation).filter(RuleEvaluation.case_id == case.id).order_by(RuleEvaluation.created_at.asc()).all()
    ledger = db.query(LedgerEntry).filter(LedgerEntry.case_id == case.id).order_by(LedgerEntry.sequence).all()
    settlements = db.query(Settlement).filter(Settlement.case_id == case.id).order_by(Settlement.created_at.desc()).all()
    settlement_lines = []
    if settlements:
        settlement_lines = db.query(SettlementLine).filter(SettlementLine.settlement_id == settlements[0].id).all()
    drafts = db.query(GrievanceDraft).filter(GrievanceDraft.case_id == case.id).order_by(GrievanceDraft.version.desc()).all()
    return {"case": case, "documents": documents, "bill_lines": lines, "clauses": clauses,
            "facts": facts, "timeline": timeline, "discrepancies": discrepancies,
            "evaluations": evaluations, "ledger": ledger, "settlements": settlements,
            "settlement_lines": settlement_lines, "drafts": drafts,
            "latest_draft": drafts[0] if drafts else None}


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    try:
        user = require_user(request, db)
    except HTTPException:
        return go("/login")
    query = request.query_params.get("q", "").strip()
    base = db.query(ClaimCase)
    if user.role not in {"reviewer", "admin"}:
        base = base.filter(ClaimCase.owner_id == user.id)
    if query:
        term = f"%{query}%"
        base = base.filter(or_(ClaimCase.claim_number.ilike(term), ClaimCase.title.ilike(term), ClaimCase.insurer_name.ilike(term), ClaimCase.patient_label.ilike(term)))
    cases = base.order_by(ClaimCase.updated_at.desc()).all()
    stats_query = db.query(ClaimCase)
    if user.role not in {"reviewer", "admin"}:
        stats_query = stats_query.filter(ClaimCase.owner_id == user.id)
    all_cases = stats_query.all()
    stats = {
        "total": len(all_cases),
        "needs_attention": sum(1 for c in all_cases if c.status in {"documents_ready", "estimate_ready", "settlement_review", "grievance_ready"}),
        "open_discrepancies": sum(db.query(Discrepancy).filter(Discrepancy.case_id == c.id, Discrepancy.status == "open").count() for c in all_cases),
        "estimated_payable": sum((money(c.estimated_payable) for c in all_cases if c.estimated_payable is not None), Decimal("0.00")),
    }
    return _template(request, "dashboard.html", user, cases=cases, stats=stats, search=query)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user_id"):
        return go("/")
    return _template(request, "login.html", None)


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if request.session.get("user_id"):
        return go("/")
    return _template(request, "register.html", None)


@app.post("/register", dependencies=[Depends(csrf_guard)])
def register(
    request: Request,
    display_name: Annotated[str, Form()],
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    password_confirm: Annotated[str, Form()],
    db: Session = Depends(get_db),
):
    try:
        enforce_rate_limit(request, "register", 5, 600)
    except HTTPException:
        flash(request, "error", "Too many account creation attempts. Try again in ten minutes.")
        return go("/register")
    display_name = display_name.strip()
    email = email.strip().lower()
    if len(display_name) < 2 or len(display_name) > 120:
        flash(request, "error", "Enter a name between 2 and 120 characters.")
        return go("/register")
    if len(email) > 255 or "@" not in email or email.startswith("@") or email.endswith("@"):
        flash(request, "error", "Enter a valid email address.")
        return go("/register")
    if password != password_confirm:
        flash(request, "error", "The password fields do not match.")
        return go("/register")
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        flash(request, "error", str(exc))
        return go("/register")
    if db.query(User).filter(User.email == email).first():
        flash(request, "error", "An account with that email address already exists. Sign in instead.")
        return go("/register")
    user = User(email=email, display_name=display_name, password_hash=password_hash, role="policyholder")
    db.add(user)
    try:
        db.commit()
    except Exception:
        db.rollback()
        flash(request, "error", "We could not create the account. Please retry with a different email address.")
        return go("/register")
    request.session.clear()
    request.session["user_id"] = user.id
    request.session["csrf"] = secrets.token_urlsafe(32)
    flash(request, "success", "Your policyholder account is ready. Create a claim to get started.")
    return go("/")


@app.post("/login", dependencies=[Depends(csrf_guard)])
def login(request: Request, email: Annotated[str, Form()], password: Annotated[str, Form()], db: Session = Depends(get_db)):
    try:
        enforce_rate_limit(request, "login", 10, 600)
    except HTTPException:
        flash(request, "error", "Too many sign-in attempts. Wait ten minutes before retrying.")
        return go("/login")
    user = db.query(User).filter(User.email == email.lower().strip(), User.active.is_(True)).first()
    if not user or not verify_password(password, user.password_hash):
        flash(request, "error", "Email or password was not recognised.")
        return go("/login")
    reset_rate_limit("login", request)
    request.session.clear()
    request.session["user_id"] = user.id
    request.session["csrf"] = secrets.token_urlsafe(32)
    flash(request, "success", f"Welcome back, {user.display_name}.")
    return go("/")


@app.post("/logout", dependencies=[Depends(csrf_guard)])
def logout(request: Request):
    request.session.clear()
    return go("/login")


@app.get("/cases/new", response_class=HTMLResponse)
def new_case_page(request: Request, user: User = Depends(current_user)):
    return _template(request, "new_case.html", user)


@app.post("/cases/new", dependencies=[Depends(csrf_guard)])
def create_case(request: Request, title: Annotated[str, Form()], insurer_name: Annotated[str, Form()],
                patient_label: Annotated[str, Form()], claim_type: Annotated[str, Form()] = "reimbursement",
                db: Session = Depends(get_db), user: User = Depends(current_user)):
    title = title.strip()[:180]
    insurer_name = insurer_name.strip()[:180]
    patient_label = patient_label.strip()[:120]
    if not title or not insurer_name or not patient_label:
        flash(request, "error", "Complete the claim title, insurer and claimant label.")
        return go("/cases/new")
    claim_number = f"INS-{datetime.now().year}-{secrets.token_hex(3).upper()}"
    case = ClaimCase(claim_number=claim_number, owner_id=user.id, title=title,
                     insurer_name=insurer_name, patient_label=patient_label,
                     claim_type=claim_type if claim_type in {"reimbursement", "cashless"} else "reimbursement")
    db.add(case); db.flush()
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="case_created", summary="Claim case created"))
    db.commit()
    flash(request, "success", f"Claim {claim_number} created. Upload the policy and itemised bill to begin.")
    return go(f"/cases/{case.id}")


@app.get("/cases/{case_id}", response_class=HTMLResponse)
def case_detail(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    return _template(request, "case_detail.html", user, **case_context(db, case))


@app.post("/cases/{case_id}/documents", dependencies=[Depends(csrf_guard)])
async def upload_document(request: Request, case_id: str, doc_type: Annotated[str, Form()],
                          file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    enforce_rate_limit(request, "upload", 30, 3600)
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        doc = create_document(db, case, user.id, file.filename or "document", raw, doc_type)
        db.commit()
        flash(request, "success", f"{doc.original_filename} parsed: {doc.page_count} page(s), {doc.extraction_method.replace('_', ' ')}.")
    except ValueError as exc:
        db.rollback()
        flash(request, "error", str(exc))
    return go(f"/cases/{case.id}")


@app.get("/documents/{document_id}/preview", response_class=HTMLResponse)
def document_preview(request: Request, document_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404)
    case_or_404(db, doc.case_id, user)
    return _template(request, "document_preview.html", user, document=doc,
                     case=db.get(ClaimCase, doc.case_id))


@app.get("/documents/{document_id}/download")
def download_document(request: Request, document_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404)
    case_or_404(db, doc.case_id, user)
    file_path = settings.storage_dir / doc.case_id / doc.stored_filename
    if not file_path.is_file():
        raise HTTPException(404, "Original file is no longer available")
    return FileResponse(file_path, media_type=doc.mime_type, filename=doc.original_filename,
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/cases/{case_id}/facts/{fact_id}/confirm", dependencies=[Depends(csrf_guard)])
def confirm_fact(request: Request, case_id: str, fact_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    fact = db.query(ExtractedFact).filter(ExtractedFact.id == fact_id, ExtractedFact.case_id == case.id).first()
    if not fact:
        raise HTTPException(404)
    fact.confirmed = True
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="fact_confirmed",
                         summary=f"Extracted fact confirmed: {fact.field_name}",
                         detail=f"Value {fact.field_value} accepted as an extracted document fact; policy settings still require separate confirmation."))
    db.commit()
    flash(request, "success", "Extracted fact marked as reviewed. It has not automatically changed the calculation inputs.")
    return go(f"/cases/{case.id}/coverage")


@app.post("/cases/{case_id}/documents/{document_id}/delete", dependencies=[Depends(csrf_guard)])
def delete_document(request: Request, case_id: str, document_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    doc = db.query(Document).filter(Document.id == document_id, Document.case_id == case.id).first()
    if not doc:
        raise HTTPException(404)
    filename = doc.stored_filename
    doc_type = doc.doc_type
    clause_ids = [c.id for c in db.query(PolicyClause).filter(PolicyClause.document_id == doc.id).all()]
    remove_document_index(db, clause_ids)
    if clause_ids:
        # Clear optional clause references before the source clauses are cascaded away.
        db.query(RuleEvaluation).filter(RuleEvaluation.matched_clause_id.in_(clause_ids)).update(
            {RuleEvaluation.matched_clause_id: None}, synchronize_session=False)
        db.query(SettlementLine).filter(SettlementLine.matched_clause_id.in_(clause_ids)).update(
            {SettlementLine.matched_clause_id: None, SettlementLine.evidence_status: "needs_explanation"},
            synchronize_session=False)
        db.query(RuleEvaluation).filter(RuleEvaluation.case_id == case.id).delete(synchronize_session=False)
        for line in db.query(BillLine).filter(BillLine.case_id == case.id).all():
            line.suggested_status = "human_review"
    db.delete(doc)
    if doc_type in {"policy", "itemized_bill"}:
        invalidate_estimate(db, case)
        if doc_type == "policy":
            case.policy_terms_confirmed = False
        if doc_type == "itemized_bill":
            remaining_lines = db.query(BillLine).filter(BillLine.case_id == case.id, BillLine.document_id != doc.id).all()
            case.submitted_amount = sum((money(line.amount) for line in remaining_lines), Decimal("0.00"))
    if doc_type == "settlement":
        case.actual_payable = None
        db.query(Discrepancy).filter(Discrepancy.case_id == case.id).delete(synchronize_session=False)
        if case.estimated_payable is not None:
            case.status = "estimate_ready"
        mark_grievance_stale(db, case)
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="document_deleted",
                         summary=f"Deleted {doc_type.replace('_', ' ')} document",
                         detail="Original file and associated extracted records were removed from the case."))
    db.commit()
    from .document_service import delete_document_file
    delete_document_file(case.id, filename)
    flash(request, "success", "Document and associated extracted records deleted from this claim.")
    return go(f"/cases/{case.id}")


@app.get("/cases/{case_id}/coverage", response_class=HTMLResponse)
def coverage_page(request: Request, case_id: str, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    ctx = case_context(db, case)
    hits = search_clauses(db, case.id, q, 12) if q.strip() else []
    waiting_clauses = [c for c in ctx["clauses"] if c.clause_type == "waiting_period"]
    benefit_clauses = [c for c in ctx["clauses"] if c.clause_type == "benefit"]
    policy_checks = []
    if waiting_clauses:
        policy_checks.append({"title": "Waiting-period applicability", "detail": "Policy wording contains waiting-period conditions. Diagnosis history, policy continuity, portability and the relevant dates have not been established by document retrieval alone.", "page": waiting_clauses[0].page_number, "document_id": waiting_clauses[0].document_id})
    if benefit_clauses:
        policy_checks.append({"title": "Pre/post-hospitalisation window", "detail": "Confirm the date range, itemised expenses and link to the admissible hospitalisation claim before applying this benefit.", "page": benefit_clauses[0].page_number, "document_id": benefit_clauses[0].document_id})
    if not case.policy_terms_confirmed:
        policy_checks.append({"title": "Policy calculation inputs are not confirmed", "detail": "Verify sum insured, balance, deductible, co-payment, room category, sub-limits and endorsements against the schedule before estimating.", "page": None, "document_id": None})
    ctx.update({"query": q, "clause_hits": hits, "policy_checks": policy_checks})
    return _template(request, "coverage.html", user, **ctx)


@app.post("/cases/{case_id}/coverage/analyze", dependencies=[Depends(csrf_guard)])
def analyze_coverage(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    results = run_coverage_analysis(db, case)
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="coverage_analysis",
                         summary="Policy clauses retrieved for bill lines", detail=f"{len(results)} line(s) evaluated; all suggestions require human review."))
    db.commit()
    flash(request, "success", f"Reviewed {len(results)} bill line(s) against the uploaded policy. Suggestions are not final decisions.")
    return go(f"/cases/{case.id}/coverage")


@app.post("/cases/{case_id}/lines/{line_id}/review", dependencies=[Depends(csrf_guard)])
def review_line(request: Request, case_id: str, line_id: str, review_status: Annotated[str, Form()],
                review_note: Annotated[str, Form()] = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    line = db.query(BillLine).filter(BillLine.id == line_id, BillLine.case_id == case.id).first()
    if not line:
        raise HTTPException(404)
    if review_status not in {"needs_review", "admissible", "excluded"}:
        raise HTTPException(422, "Invalid review status")
    line.review_status = review_status
    invalidate_estimate(db, case)
    line.review_note = review_note.strip()[:1500]
    line.reviewed_by = user.id if review_status != "needs_review" else None
    line.reviewed_at = datetime.now(timezone.utc) if review_status != "needs_review" else None
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="bill_line_reviewed",
                         summary=f"Bill line reviewed: {line.description[:80]}", detail=f"Status set to {review_status}."))
    db.commit()
    flash(request, "success", "Bill line review saved.")
    return go(f"/cases/{case.id}/coverage")


@app.post("/cases/{case_id}/policy-settings", dependencies=[Depends(csrf_guard)])
def update_policy_settings(request: Request, case_id: str,
                           sum_insured: Annotated[str, Form()], remaining_sum_insured: Annotated[str, Form()],
                           deductible: Annotated[str, Form()] = "0", copay_percent: Annotated[str, Form()] = "0",
                           aggregate_sublimit: Annotated[str, Form()] = "", room_rent_limit_per_day: Annotated[str, Form()] = "",
                           hospital_days: Annotated[int, Form()] = 1,
                           policy_terms_confirmed: Annotated[str | None, Form()] = None,
                           db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    try:
        si, remaining, ded = money(sum_insured), money(remaining_sum_insured), money(deductible)
        copay = Decimal(copay_percent) / Decimal("100")
        sublimit = money(aggregate_sublimit) if aggregate_sublimit.strip() else None
        room = money(room_rent_limit_per_day) if room_rent_limit_per_day.strip() else None
        if si < 0 or remaining < 0 or ded < 0 or (sublimit is not None and sublimit < 0) or (room is not None and room < 0):
            raise ValueError("Policy amounts cannot be negative")
        if not Decimal("0") <= copay <= Decimal("1"):
            raise ValueError("Co-payment must be between 0 and 100 percent")
        if not 1 <= hospital_days <= 365:
            raise ValueError("Hospital days must be between 1 and 365")
        if remaining > si and si > 0:
            raise ValueError("Remaining sum insured cannot exceed the total sum insured")
        if si <= 0:
            raise ValueError("Total sum insured must be greater than zero")
        case.sum_insured, case.remaining_sum_insured, case.deductible = si, remaining, ded
        case.copay_rate, case.aggregate_sublimit, case.room_rent_limit_per_day = copay, sublimit, room
        case.hospital_days = hospital_days
        case.policy_terms_confirmed = policy_terms_confirmed == "yes"
        invalidate_estimate(db, case)
        db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="policy_settings_updated",
                             summary="Policy calculation inputs updated", detail="Human-confirmed values recorded for claim estimate."))
        db.commit()
        flash(request, "success", "Policy calculation settings saved.")
    except (InvalidOperation, ValueError) as exc:
        db.rollback()
        flash(request, "error", str(exc))
    return go(f"/cases/{case.id}/coverage")


@app.post("/cases/{case_id}/estimate", dependencies=[Depends(csrf_guard)])
def estimate(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    try:
        result = calculate_estimate(db, case, user.id)
        db.commit()
        flash(request, "success", f"Estimate calculated: ₹{Decimal(result['insurer_estimate']):,.2f} insurer contribution.")
    except ValueError as exc:
        db.rollback()
        flash(request, "error", str(exc))
    return go(f"/cases/{case.id}/coverage")


@app.get("/cases/{case_id}/settlement", response_class=HTMLResponse)
def settlement_page(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    return _template(request, "settlement.html", user, **case_context(db, case))


@app.post("/cases/{case_id}/settlement", dependencies=[Depends(csrf_guard)])
async def upload_settlement(request: Request, case_id: str, file: UploadFile = File(...),
                            db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    enforce_rate_limit(request, "upload", 30, 3600)
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        doc = create_document(db, case, user.id, file.filename or "settlement", raw, "settlement")
        settlement = db.query(Settlement).filter(Settlement.case_id == case.id, Settlement.document_id == doc.id).first()
        case.actual_payable = None
        db.query(Discrepancy).filter(Discrepancy.case_id == case.id).delete(synchronize_session=False)
        mark_grievance_stale(db, case)
        db.commit()
        if not settlement or settlement.approved_amount is None:
            flash(request, "warning", "Settlement uploaded, but an approved/payable total could not be extracted. Review the document text and correct the data before reconciliation.")
        else:
            flash(request, "success", f"Settlement parsed; approved amount found: ₹{money(settlement.approved_amount):,.2f}.")
    except ValueError as exc:
        db.rollback(); flash(request, "error", str(exc))
    return go(f"/cases/{case.id}/settlement")


@app.post("/cases/{case_id}/settlement/reconcile", dependencies=[Depends(csrf_guard)])
def reconcile(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    settlement = db.query(Settlement).filter(Settlement.case_id == case.id).order_by(Settlement.created_at.desc()).first()
    if not settlement:
        flash(request, "error", "Upload an insurer settlement statement first.")
        return go(f"/cases/{case.id}/settlement")
    try:
        items = reconcile_settlement(db, case, settlement, user.id)
        db.commit()
        flash(request, "success", f"Settlement reconciled. {len(items)} issue(s) need attention or explanation.")
    except ValueError as exc:
        db.rollback(); flash(request, "error", str(exc))
    return go(f"/cases/{case.id}/settlement")


def generate_grievance_text(case: ClaimCase, discrepancies: list[Discrepancy], settlement: Settlement | None, db: Session) -> str:
    actual = money(case.actual_payable) if case.actual_payable is not None else None
    expected = money(case.estimated_payable) if case.estimated_payable is not None else None
    paragraphs = [
        "To,\nThe Grievance Redressal Officer\n" + case.insurer_name,
        f"Subject: Request for review and itemised explanation of health insurance claim {case.claim_number}",
        f"I am writing to request a review of the settlement communication for claim {case.claim_number} under policy {case.policy_number_masked}. The claim relates to {case.title.lower()}.",
    ]
    if actual is not None:
        paragraphs.append(f"The uploaded settlement statement records an approved amount of INR {actual:,.2f}. Insii's illustrative estimate based on the reviewed bill classifications and the policy settings entered for this case is INR {expected:,.2f}.")
    paragraphs.append("I understand that the estimate is a decision-support calculation and may not reflect every term, endorsement, medical-document requirement or insurer assessment. I am therefore requesting clarification and review rather than asserting that the settlement is incorrect.")
    if discrepancies:
        paragraphs.append("Points requiring a written, clause-specific explanation:")
        for index, item in enumerate(discrepancies, start=1):
            amount = f" (INR {money(item.amount):,.2f})" if item.amount is not None else ""
            source_details = []
            for ref in (item.evidence_refs or []):
                if ref.startswith("settlement_line:"):
                    settlement_line = db.get(SettlementLine, ref.split(":", 1)[1])
                    if settlement_line:
                        source_details.append(f"settlement statement, page {settlement_line.page_number}")
                        if settlement_line.matched_clause_id:
                            clause = db.get(PolicyClause, settlement_line.matched_clause_id)
                            if clause:
                                source_details.append(f"policy clause '{clause.title}' (page {clause.page_number})")
                elif ref.startswith("document:"):
                    source_doc = db.get(Document, ref.split(":", 1)[1])
                    if source_doc:
                        source_details.append(source_doc.original_filename)
            evidence = " Evidence: " + "; ".join(dict.fromkeys(source_details)) + "." if source_details else ""
            paragraphs.append(f"{index}. {item.title}{amount}. {item.explanation}{evidence}")
    policy_clauses = db.query(PolicyClause).filter(PolicyClause.case_id == case.id).order_by(PolicyClause.page_number).all()
    if policy_clauses:
        paragraphs.append("Policy evidence reviewed (see the uploaded original wording for full context):")
        for clause in policy_clauses:
            if clause.clause_type in {"exclusion", "limit", "cost_sharing", "waiting_period"}:
                paragraphs.append(f"- {clause.title} — policy document page {clause.page_number} (section {clause.section_ref}).")
    paragraphs.extend([
        "Please provide the exact policy wording, schedule or endorsement relied upon for each deduction, the calculation used, and any additional document or clarification required to reassess the claim.",
        "I am enclosing the policy document, itemised hospital bill, discharge summary, pre-authorisation record and settlement statement available in this claim file. Please acknowledge receipt and share the grievance reference number and response timeline.",
        "Thank you,\n[Policyholder name]\n[Contact details]\n[Date]",
        "\nEvidence references (for your review): see the attached policy clause excerpts and source-page references in the Insii case file. This draft must be checked and edited before sending."
    ])
    return "\n\n".join(paragraphs)


@app.get("/cases/{case_id}/grievance", response_class=HTMLResponse)
def grievance_page(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    return _template(request, "grievance.html", user, **case_context(db, case))


@app.post("/cases/{case_id}/grievance/generate", dependencies=[Depends(csrf_guard)])
def generate_grievance(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    discrepancies = db.query(Discrepancy).filter(Discrepancy.case_id == case.id, Discrepancy.status == "open").all()
    settlement = db.query(Settlement).filter(Settlement.case_id == case.id).order_by(Settlement.created_at.desc()).first()
    content = generate_grievance_text(case, discrepancies, settlement, db)
    latest = db.query(GrievanceDraft).filter(GrievanceDraft.case_id == case.id).order_by(GrievanceDraft.version.desc()).first()
    draft = GrievanceDraft(case_id=case.id, version=(latest.version + 1 if latest else 1), content=content, created_by=user.id)
    db.add(draft); case.status = "grievance_ready"
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="grievance_drafted",
                         summary="Evidence-linked grievance draft generated", detail="Draft requires policyholder review and approval before sending."))
    db.commit()
    flash(request, "success", "A grievance draft has been prepared. Review every statement and evidence reference before sending.")
    return go(f"/cases/{case.id}/grievance")


@app.post("/cases/{case_id}/grievance/save", dependencies=[Depends(csrf_guard)])
def save_grievance(request: Request, case_id: str, content: Annotated[str, Form()],
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    if len(content.strip()) < 100 or len(content) > 30000:
        flash(request, "error", "Draft must contain between 100 and 30,000 characters.")
        return go(f"/cases/{case.id}/grievance")
    latest = db.query(GrievanceDraft).filter(GrievanceDraft.case_id == case.id).order_by(GrievanceDraft.version.desc()).first()
    draft = GrievanceDraft(case_id=case.id, version=(latest.version + 1 if latest else 1),
                           content=content, created_by=user.id, status="draft")
    db.add(draft)
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="grievance_edited",
                         summary="Grievance draft edited and saved"))
    db.commit()
    flash(request, "success", "Your edited grievance draft was saved.")
    return go(f"/cases/{case.id}/grievance")


@app.get("/cases/{case_id}/grievance/download")
def download_grievance(request: Request, case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    draft = db.query(GrievanceDraft).filter(GrievanceDraft.case_id == case.id).order_by(GrievanceDraft.version.desc()).first()
    if not draft:
        raise HTTPException(404, "Generate a grievance draft first")
    return Response(draft.content, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{case.claim_number}-grievance.txt"', "Cache-Control": "no-store"})


@app.post("/cases/{case_id}/ai-note", dependencies=[Depends(csrf_guard)])
async def create_ai_note(request: Request, case_id: str, consent_external: Annotated[str | None, Form()] = None,
                         db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    if consent_external != "yes":
        flash(request, "error", "Explicit consent is required before sending de-identified claim context to an external AI provider.")
        return go(f"/cases/{case.id}/coverage")
    enforce_rate_limit(request, "ai_assist", 5, 60)
    if not ai_is_configured():
        flash(request, "warning", "No external AI provider is configured. Retrieval, deterministic calculations and grievance templates remain available.")
        return go(f"/cases/{case.id}/coverage")
    clauses = db.query(PolicyClause).filter(PolicyClause.case_id == case.id).limit(20).all()
    lines = db.query(BillLine).filter(BillLine.case_id == case.id).all()
    context = {"instruction": "Explain relevant evidence and unresolved questions only.",
               "bill_lines": [{"description": l.description, "category": l.category, "amount": str(l.amount), "review_status": l.review_status} for l in lines],
               "policy_excerpts": [{"id": c.id, "title": c.title, "text": c.source_excerpt, "page": c.page_number} for c in clauses],
               "warning": "Synthetic/demo data or de-identified data only. Do not infer coverage or legality."}
    try:
        note, model = await draft_explanation(context, {c.id for c in clauses})
        case.ai_note, case.ai_model, case.ai_note_created_at = note, model, datetime.now(timezone.utc)
        db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="ai_note_created",
                             summary="Optional AI evidence summary created", detail=f"Provider model: {model}. Output is non-authoritative."))
        db.commit()
        flash(request, "success", f"AI evidence summary created using {model}. Verify every source before relying on it.")
    except (AIUnavailable, ValueError, KeyError, httpx.HTTPError, json.JSONDecodeError) as exc:
        db.rollback(); flash(request, "error", f"AI assist unavailable: {str(exc)[:250]}")
    return go(f"/cases/{case.id}/coverage")



@app.get("/review", response_class=HTMLResponse)
def reviewer_queue(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role not in {"reviewer", "admin"}:
        raise HTTPException(403, "Reviewer access required")
    cases = db.query(ClaimCase).order_by(ClaimCase.updated_at.desc()).all()
    queue = []
    for case in cases:
        unreviewed = db.query(BillLine).filter(BillLine.case_id == case.id, BillLine.review_status == "needs_review").count()
        unresolved = db.query(Discrepancy).filter(Discrepancy.case_id == case.id, Discrepancy.status == "open").count()
        queue.append({"case": case, "unreviewed": unreviewed, "unresolved": unresolved})
    return _template(request, "reviewer.html", user, queue=queue)


@app.post("/review/{case_id}/note", dependencies=[Depends(csrf_guard)])
def reviewer_note(request: Request, case_id: str, note: Annotated[str, Form()],
                  db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role not in {"reviewer", "admin"}:
        raise HTTPException(403)
    case = case_or_404(db, case_id, user)
    db.add(TimelineEvent(case_id=case.id, actor_id=user.id, action="reviewer_note",
                         summary="Reviewer recorded a case note", detail=note.strip()[:2000]))
    db.commit()
    flash(request, "success", "Reviewer note saved to the case history.")
    return go(f"/cases/{case.id}")


# ------------------------- Authenticated JSON API -------------------------
@app.get("/api/cases")
def api_cases(db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(ClaimCase)
    if user.role not in {"reviewer", "admin"}:
        q = q.filter(ClaimCase.owner_id == user.id)
    return [{"id": c.id, "claim_number": c.claim_number, "title": c.title, "status": c.status,
             "insurer": c.insurer_name, "submitted_amount": str(c.submitted_amount),
             "estimated_payable": str(c.estimated_payable) if c.estimated_payable is not None else None} for c in q.order_by(ClaimCase.updated_at.desc()).all()]


@app.get("/api/cases/{case_id}")
def api_case(case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    ctx = case_context(db, case)
    return {"id": case.id, "claim_number": case.claim_number, "status": case.status,
            "submitted_amount": str(case.submitted_amount), "estimate": case.estimate_json,
            "documents": [{"id": d.id, "filename": d.original_filename, "type": d.doc_type, "pages": d.page_count, "parse_status": d.parse_status} for d in ctx["documents"]],
            "bill_lines": [{"id": l.id, "description": l.description, "amount": str(l.amount), "category": l.category, "review_status": l.review_status, "page": l.page_number} for l in ctx["bill_lines"]],
            "discrepancies": [{"id": d.id, "title": d.title, "classification": d.classification, "amount": str(d.amount) if d.amount is not None else None} for d in ctx["discrepancies"]]}


@app.get("/api/cases/{case_id}/clauses")
def api_clause_search(case_id: str, q: str, limit: int = 8, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case_or_404(db, case_id, user)
    hits = search_clauses(db, case_id, q, max(1, min(limit, 20)))
    return [{"id": h.clause.id, "title": h.clause.title, "text": h.clause.source_excerpt,
             "type": h.clause.clause_type, "page": h.clause.page_number,
             "score": h.score, "retrieval": h.method,
             "document_id": h.clause.document_id} for h in hits]


@app.post("/api/cases/{case_id}/analyze", dependencies=[Depends(csrf_guard)])
def api_analyze(case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    results = run_coverage_analysis(db, case)
    db.commit()
    return {"evaluated": len(results), "message": "Suggestions require human confirmation.",
            "results": [{"bill_line_id": r.bill_line_id, "outcome": r.outcome, "rationale": r.rationale,
                         "matched_clause_id": r.matched_clause_id, "score": str(r.retrieval_score)} for r in results]}


@app.post("/api/cases/{case_id}/estimate", dependencies=[Depends(csrf_guard)])
def api_estimate(case_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    case = case_or_404(db, case_id, user)
    try:
        result = calculate_estimate(db, case, user.id)
        db.commit()
        return result
    except ValueError as exc:
        db.rollback(); raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health():
    return {"status": "ok", "service": "insii", "version": "0.2.0"}


@app.get("/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        raise HTTPException(503, "Database unavailable") from exc


def _format_inr(value):
    if value is None:
        return "—"
    try:
        number = Decimal(str(value))
    except Exception:
        return str(value)
    # Indian digit grouping for readable amounts.
    sign = "-" if number < 0 else ""
    whole, dot, frac = f"{abs(number):,.2f}".partition(".")
    parts = whole.replace(",", "")
    if len(parts) > 3:
        last3, rest = parts[-3:], parts[:-3]
        grouped = last3
        while rest:
            grouped = rest[-2:] + "," + grouped
            rest = rest[:-2]
    else:
        grouped = parts
    return f"{sign}₹{grouped}.{frac}"


templates.env.filters["inr"] = _format_inr
templates.env.filters["dt"] = lambda value: value.strftime("%d %b %Y · %H:%M") if value else "—"
templates.env.filters["status_label"] = lambda value: str(value or "unknown").replace("_", " ").title()
