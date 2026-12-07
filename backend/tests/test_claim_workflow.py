from __future__ import annotations

import io
import re
from decimal import Decimal

from reportlab.pdfgen import canvas

from app.database import SessionLocal
from app.models import BillLine, ClaimCase, Discrepancy, GrievanceDraft, PolicyClause, User
from app.security import hash_password
from conftest import get_case_id, get_csrf, sign_in


def _pdf(title: str, rows: list[str]) -> bytes:
    output = io.BytesIO()
    page = canvas.Canvas(output, pagesize=(595, 842))
    page.setFont("Helvetica-Bold", 14); page.drawString(45, 790, title)
    page.setFont("Helvetica", 10)
    y = 755
    for row in rows:
        page.drawString(45, y, row); y -= 24
    page.save()
    return output.getvalue()


def test_policyholder_login_dashboard_and_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Sign in" in response.text
    sign_in(client)
    response = client.get("/")
    assert response.status_code == 200
    assert "Claims overview" in response.text
    assert "INS-2026-0418" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_seeded_case_has_parsed_synthetic_documents_and_page_provenance(client):
    sign_in(client)
    case_id = get_case_id(client)
    response = client.get(f"/api/cases/{case_id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data["documents"]) == 5
    assert len(data["bill_lines"]) == 9
    assert all(line["page"] >= 1 for line in data["bill_lines"])
    with SessionLocal() as db:
        assert db.query(PolicyClause).filter(PolicyClause.case_id == case_id).count() >= 7


def test_full_claim_estimate_reconciliation_and_grievance_journey(client):
    sign_in(client)
    case_id = get_case_id(client)
    page = client.get(f"/cases/{case_id}/coverage")
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)', page.text).group(1)

    analysis = client.post(f"/api/cases/{case_id}/analyze", headers={"x-csrf-token": csrf})
    assert analysis.status_code == 200
    assert analysis.json()["evaluated"] == 9
    assert "human confirmation" in analysis.json()["message"].lower()

    with SessionLocal() as db:
        case = db.get(ClaimCase, case_id)
        assert case is not None
        line = db.query(BillLine).filter(BillLine.case_id == case_id).first()
        line_id = line.id
        case_id_copy = case.id
    # A material review change invalidates the prior estimate and calculation ledger.
    review = client.post(f"/cases/{case_id_copy}/lines/{line_id}/review",
                         data={"csrf_token": csrf, "review_status": "needs_review", "review_note": "Re-check this line."})
    assert review.status_code == 200
    blocked = client.post(f"/api/cases/{case_id}/estimate", headers={"x-csrf-token": csrf})
    assert blocked.status_code == 422
    assert "unreviewed" in blocked.json()["detail"].lower()
    client.post(f"/cases/{case_id}/lines/{line_id}/review",
                data={"csrf_token": csrf, "review_status": "admissible", "review_note": "Source checked."})

    estimate = client.post(f"/api/cases/{case_id}/estimate", headers={"x-csrf-token": csrf})
    assert estimate.status_code == 200
    assert Decimal(estimate.json()["insurer_estimate"]) == Decimal("212400.00")
    assert Decimal(estimate.json()["customer_liability"]) == Decimal("50600.00")
    assert estimate.json()["calculation_profile"] == "insii-linear-v1"
    assert len(estimate.json()["ledger"]) >= 8

    reconcile = client.post(f"/cases/{case_id}/settlement/reconcile", data={"csrf_token": csrf})
    assert reconcile.status_code == 200
    settlement_page = client.get(f"/cases/{case_id}/settlement")
    assert "Other adjustment" in settlement_page.text
    assert "lower than estimate" in settlement_page.text.lower()

    generated = client.post(f"/cases/{case_id}/grievance/generate", data={"csrf_token": csrf})
    assert generated.status_code == 200
    draft = client.get(f"/cases/{case_id}/grievance")
    assert draft.status_code == 200
    assert "Other adjustment - no clause identified" in draft.text
    download = client.get(f"/cases/{case_id}/grievance/download")
    assert download.status_code == 200
    assert "page 1" in download.text.lower()
    assert "request a review" in download.text.lower()
    assert "fraudulent" not in download.text.lower()
    with SessionLocal() as db:
        assert db.query(GrievanceDraft).filter(GrievanceDraft.case_id == case_id).count() == 1
        assert db.query(Discrepancy).filter(Discrepancy.case_id == case_id).count() >= 1


def test_upload_extraction_policy_retrieval_and_duplicate_guard(client):
    sign_in(client)
    csrf = get_csrf(client)
    response = client.post("/cases/new", data={"csrf_token": csrf, "title": "Uploaded document test",
        "insurer_name": "Test insurer", "patient_label": "Synthetic patient", "claim_type": "reimbursement"})
    assert response.status_code == 200
    match = re.search(r"/cases/([0-9a-f-]{36})", str(response.url))
    assert match
    case_id = match.group(1)
    policy = _pdf("Policy wording", [
        "SUM INSURED: Rs 200000.00",
        "Room rent limit: Rs 4000.00 per day",
        "SECTION 2 - Room rent limit",
        "Room rent and boarding charges are capped at Rs 4000.00 per day for the eligible room category.",
        "SECTION 3 - Co-payment",
        "A co-payment of 10 percent applies to the admissible claim amount after limits.",
    ])
    bill = _pdf("Hospital bill", ["Room rent (2 days) 10000.00", "Total amount claimed 10000.00"])
    uploaded_policy = client.post(f"/cases/{case_id}/documents", data={"csrf_token": csrf, "doc_type": "policy"},
                                  files={"file": ("policy.pdf", policy, "application/pdf")})
    assert uploaded_policy.status_code == 200
    uploaded_bill = client.post(f"/cases/{case_id}/documents", data={"csrf_token": csrf, "doc_type": "itemized_bill"},
                                files={"file": ("bill.pdf", bill, "application/pdf")})
    assert uploaded_bill.status_code == 200
    data = client.get(f"/api/cases/{case_id}").json()
    assert len(data["bill_lines"]) == 1
    assert data["bill_lines"][0]["description"].lower().startswith("room rent")
    hits = client.get(f"/api/cases/{case_id}/clauses", params={"q": "room rent capped per day"})
    assert hits.status_code == 200
    assert hits.json()
    assert hits.json()[0]["page"] == 1
    duplicate = client.post(f"/cases/{case_id}/documents", data={"csrf_token": csrf, "doc_type": "policy"},
                            files={"file": ("policy-copy.pdf", policy, "application/pdf")})
    assert duplicate.status_code == 200
    assert "already been uploaded" in duplicate.text


def test_invalid_upload_is_rejected_without_creating_document(client):
    sign_in(client)
    case_id = get_case_id(client)
    csrf = get_csrf(client)
    response = client.post(f"/cases/{case_id}/documents", data={"csrf_token": csrf, "doc_type": "policy"},
                           files={"file": ("fake.pdf", b"not a PDF", "application/pdf")})
    assert response.status_code == 200
    assert "valid PDF signature" in response.text
    data = client.get(f"/api/cases/{case_id}").json()
    assert len(data["documents"]) == 5


def test_case_level_authorisation_does_not_leak_another_users_case(client):
    sign_in(client)
    case_id = get_case_id(client)
    with SessionLocal() as db:
        second = User(email="second@example.test", display_name="Second User",
                      password_hash=hash_password("SecondUserPassword123!"), role="policyholder")
        db.add(second); db.flush()
        other = ClaimCase(claim_number="INS-2026-SECOND", owner_id=second.id, title="Private case",
                          patient_label="Second", insurer_name="Insurer")
        db.add(other); db.commit()
        other_id = other.id
    client.post("/logout", data={"csrf_token": get_csrf(client)})
    sign_in(client, "second@example.test", "SecondUserPassword123!")
    assert client.get(f"/cases/{case_id}").status_code == 404
    assert client.get(f"/api/cases/{other_id}").status_code == 200


def test_csrf_required_and_reviewer_role_is_enforced(client):
    sign_in(client)
    case_id = get_case_id(client)
    assert client.post(f"/cases/{case_id}/estimate").status_code == 403
    assert client.get("/review").status_code == 403
    client.post("/logout", data={"csrf_token": get_csrf(client)})
    sign_in(client, "reviewer@insii.demo", "InsiiReview2026!")
    assert client.get("/review").status_code == 200


def test_estimate_is_invalidated_when_policy_input_changes(client):
    sign_in(client)
    case_id = get_case_id(client)
    page = client.get(f"/cases/{case_id}/coverage")
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)', page.text).group(1)
    response = client.post(f"/cases/{case_id}/policy-settings", data={
        "csrf_token": csrf, "sum_insured": "500000", "remaining_sum_insured": "420000",
        "deductible": "1000", "copay_percent": "10", "aggregate_sublimit": "",
        "room_rent_limit_per_day": "5000", "hospital_days": "5", "policy_terms_confirmed": "yes"
    })
    assert response.status_code == 200
    with SessionLocal() as db:
        case = db.get(ClaimCase, case_id)
        assert case.estimate_json is None
        assert case.estimated_payable is None


def test_extracted_facts_are_reviewable_and_source_download_is_protected(client):
    from app.models import Document, ExtractedFact, TimelineEvent

    sign_in(client)
    case_id = get_case_id(client)
    with SessionLocal() as db:
        fact = db.query(ExtractedFact).filter(
            ExtractedFact.case_id == case_id, ExtractedFact.field_name == "sum_insured"
        ).first()
        policy_doc = db.query(Document).filter(
            Document.case_id == case_id, Document.doc_type == "policy"
        ).first()
        assert fact and policy_doc
        fact_id, doc_id = fact.id, policy_doc.id
    download = client.get(f"/documents/{doc_id}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF-")
    assert download.headers["cache-control"] == "private, no-store"
    page = client.get(f"/cases/{case_id}/coverage")
    assert "EXTRACTED POLICY FACTS" in page.text
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)', page.text).group(1)
    response = client.post(f"/cases/{case_id}/facts/{fact_id}/confirm", data={"csrf_token": csrf})
    assert response.status_code == 200
    with SessionLocal() as db:
        assert db.get(ExtractedFact, fact_id).confirmed is True
        assert db.query(TimelineEvent).filter(
            TimelineEvent.case_id == case_id, TimelineEvent.action == "fact_confirmed"
        ).count() == 1


def test_policy_document_deletion_detaches_clause_references_and_invalidates_result(client):
    from app.models import Document, PolicyClause, RuleEvaluation, SettlementLine

    sign_in(client)
    case_id = get_case_id(client)
    with SessionLocal() as db:
        case = db.get(ClaimCase, case_id)
        policy_doc = db.query(Document).filter(
            Document.case_id == case_id, Document.doc_type == "policy"
        ).first()
        assert policy_doc
        document_id, stored_filename = policy_doc.id, policy_doc.stored_filename
        assert db.query(PolicyClause).filter(PolicyClause.document_id == document_id).count() > 0
        assert db.query(RuleEvaluation).filter(RuleEvaluation.case_id == case_id).count() > 0
        assert case.estimate_json is not None
    page = client.get(f"/cases/{case_id}")
    csrf = re.search(r'<meta name="csrf-token" content="([^"]+)', page.text).group(1)
    response = client.post(f"/cases/{case_id}/documents/{document_id}/delete", data={"csrf_token": csrf})
    assert response.status_code == 200
    with SessionLocal() as db:
        case = db.get(ClaimCase, case_id)
        assert db.get(Document, document_id) is None
        assert db.query(PolicyClause).filter(PolicyClause.document_id == document_id).count() == 0
        assert db.query(RuleEvaluation).filter(RuleEvaluation.case_id == case_id).count() == 0
        assert case.policy_terms_confirmed is False
        assert case.estimate_json is None
        assert case.estimated_payable is None
        assert all(line.matched_clause_id is None for line in db.query(SettlementLine).all())


def test_public_registration_creates_policyholder_only_and_enforces_password(client):
    page = client.get("/register")
    assert page.status_code == 200
    csrf = re.search(r'name="csrf_token" value="([^"]+)', page.text).group(1)
    weak = client.post("/register", data={
        "csrf_token": csrf, "display_name": "New User", "email": "new@example.test",
        "password": "short", "password_confirm": "short",
    })
    assert weak.status_code == 200
    assert "at least 12 characters" in weak.text

    page = client.get("/register")
    csrf = re.search(r'name="csrf_token" value="([^"]+)', page.text).group(1)
    created = client.post("/register", data={
        "csrf_token": csrf, "display_name": "New User", "email": "NEW@example.test",
        "password": "NewUserStrongPassword!", "password_confirm": "NewUserStrongPassword!",
    })
    assert created.status_code == 200
    assert "/login" not in str(created.url)
    assert "New User" in client.get("/").text
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "new@example.test").one()
        assert user.role == "policyholder"


def test_registration_does_not_allow_privilege_escalation_or_duplicate_email(client):
    page = client.get("/register")
    csrf = re.search(r'name="csrf_token" value="([^"]+)', page.text).group(1)
    duplicate = client.post("/register", data={
        "csrf_token": csrf, "display_name": "Attacker", "email": "reviewer@insii.demo",
        "password": "LongStrongPassword!123", "password_confirm": "LongStrongPassword!123",
        "role": "admin",
    })
    assert duplicate.status_code == 200
    assert "already exists" in duplicate.text
    assert client.get("/review").url.path == "/login"
