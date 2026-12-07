"""Deterministic synthetic demo data. No real patient, insurer or policyholder data."""
from __future__ import annotations

import io
from decimal import Decimal
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from .config import settings
from .document_service import create_document
from .models import ClaimCase, TimelineEvent, User, BillLine, Settlement
from .rules import run_coverage_analysis, calculate_estimate, reconcile_settlement
from .security import hash_password


def _pdf_bytes(title: str, rows: list[str]) -> bytes:
    out = io.BytesIO()
    page = canvas.Canvas(out, pagesize=(595, 842))
    page.setTitle(title)
    page.setFont("Helvetica-Bold", 15)
    page.drawString(48, 796, title)
    page.setFont("Helvetica", 9)
    y = 765
    for row in rows:
        if row == "__NEW_PAGE__":
            page.showPage(); page.setFont("Helvetica", 9); y = 790
            continue
        if row.startswith("## "):
            page.setFont("Helvetica-Bold", 10)
            y -= 7
            page.drawString(48, y, row[3:])
            page.setFont("Helvetica", 9)
            y -= 17
        else:
            page.drawString(48, y, row[:105])
            y -= 16
        if y < 58:
            page.showPage(); page.setFont("Helvetica", 9); y = 790
    page.save()
    return out.getvalue()


def seed_demo(db: Session) -> None:
    if not settings.seed_demo:
        return
    policyholder = db.query(User).filter(User.email == settings.demo_policyholder_email).first()
    if not policyholder:
        policyholder = User(email=settings.demo_policyholder_email, display_name="Demo Policyholder",
                            password_hash=hash_password(settings.demo_policyholder_password), role="policyholder")
        db.add(policyholder)
    reviewer = db.query(User).filter(User.email == settings.demo_reviewer_email).first()
    if not reviewer:
        reviewer = User(email=settings.demo_reviewer_email, display_name="Claims Reviewer",
                        password_hash=hash_password(settings.demo_reviewer_password), role="reviewer")
        db.add(reviewer)
    db.flush()

    case = db.query(ClaimCase).filter(ClaimCase.claim_number == "INS-2026-0418").first()
    if case:
        return
    case = ClaimCase(
        claim_number="INS-2026-0418", owner_id=policyholder.id,
        title="In-patient hospitalisation reimbursement", patient_label="A. Sharma (synthetic)",
        insurer_name="Aster Mutual Health (synthetic)", policy_number_masked="HLP-••••-4821",
        hospital_label="Northstar Medical Centre (synthetic)", claim_type="reimbursement",
        status="documents_pending", hospital_days=5, currency="INR",
        sum_insured=Decimal("500000.00"), remaining_sum_insured=Decimal("420000.00"),
        deductible=Decimal("0.00"), copay_rate=Decimal("0.1000"),
        aggregate_sublimit=None, room_rent_limit_per_day=Decimal("5000.00"),
        policy_terms_confirmed=True, demo_case=True,
    )
    db.add(case); db.flush()

    policy = _pdf_bytes("Synthetic Health Policy - Schedule and Wording", [
        "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL INSURANCE CONTRACT",
        "Policyholder: A. Sharma (fictional) | Product: Family Secure Plus (fictional)",
        "Policy start date: 01-04-2025 | Policy number: HLP-DEMO-4821",
        "Sum insured: Rs 500000.00 | Remaining sum insured: Rs 420000.00",
        "Deductible: Rs 0.00 | Co-payment: 10% | Room rent limit: Rs 5000.00 per day",
        "## SECTION 1 - In-patient hospitalisation cover",
        "Eligible medically necessary in-patient hospitalisation expenses are covered subject to the limits, exclusions, waiting periods and conditions in this policy wording and its schedule.",
        "## SECTION 2 - Room rent and boarding limit",
        "Room rent and boarding charges are capped at Rs 5000.00 per day for the eligible room category. The room category and any associated proportionate deduction must be checked against the policy schedule and endorsements before final claim calculation.",
        "## SECTION 3 - Co-payment",
        "A co-payment of 10 percent applies to the admissible claim amount after applicable limits and deductible, subject to the precise policy schedule and product conditions.",
        "## SECTION 4 - Non-medical exclusions",
        "Personal comfort items, toiletries, attendant meals and guest food are not covered unless an applicable add-on or written endorsement states otherwise. A generic consumable label is not enough by itself to establish exclusion; medical necessity and the applicable non-payable list must be reviewed.",
        "## SECTION 5 - Waiting periods",
        "Pre-existing disease waiting periods and specified disease waiting periods apply as stated in the policy schedule. The relevant diagnosis date, continuity and portability history must be checked before deciding whether a waiting period applies.",
        "## SECTION 6 - Pre and post hospitalisation",
        "Eligible pre-hospitalisation expenses may be covered for 60 days and eligible post-hospitalisation expenses for 90 days, subject to the terms and linked admissible hospitalisation claim.",
        "## SECTION 7 - Claims and documents",
        "The policyholder should provide itemised bills, payment receipts, discharge summary, prescriptions, investigation reports and other records reasonably required to assess the claim.",
    ])
    bill = _pdf_bytes("Synthetic Hospital Itemised Bill", [
        "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL HOSPITAL BILL",
        "Patient: A. Sharma (fictional) | Hospital: Northstar Medical Centre (fictional)",
        "Admission: 11-10-2026 | Discharge: 16-10-2026 | Five inpatient days",
        "## ITEMISED CHARGES (amounts in INR)",
        "Room rent (5 days) 40000.00",
        "ICU and monitoring charges 35000.00",
        "Surgeon and anaesthetist fees 65000.00",
        "Diagnostics and laboratory investigations 24000.00",
        "Pharmacy and prescribed medicines 28000.00",
        "Surgery and procedure charges 47000.00",
        "Surgical consumables (clinical use) 12000.00",
        "Personal comfort items 8000.00",
        "Attendant meals 4000.00",
        "Total amount claimed 263000.00",
        "Paid by patient: Rs 263000.00 | Receipt: DEMO-REC-118",
    ])
    discharge = _pdf_bytes("Synthetic Discharge Summary", [
        "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL MEDICAL RECORD",
        "Patient: A. Sharma (fictional) | Admission: 11-10-2026 | Discharge: 16-10-2026",
        "Diagnosis: Acute appendicitis (fictional scenario).",
        "Procedure: Laparoscopic appendectomy (fictional scenario).",
        "Discharge condition: Stable. Follow-up advised in seven days.",
        "This synthetic document is created for application demonstration and is not medical advice.",
    ])
    preauth = _pdf_bytes("Synthetic Pre-authorisation Response", [
        "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL INSURER DECISION",
        "Claim reference: INS-2026-0418 | Request received: 11-10-2026",
        "Initial cashless pre-authorisation: provisional approval up to Rs 150000.00",
        "Final admissibility is subject to original bills, policy terms, medical records and final assessment.",
    ])
    settlement = _pdf_bytes("Synthetic Final Claim Settlement Statement", [
        "SYNTHETIC DEMONSTRATION DOCUMENT - NOT A REAL SETTLEMENT",
        "Claim reference: INS-2026-0418 | Settlement reference: SET-DEMO-0418",
        "Total amount claimed: Rs 263000.00",
        "Net approved amount: Rs 198400.00",
        "## DEDUCTION BREAKDOWN (amounts in INR)",
        "Non-payable personal and attendant charges 12000.00",
        "Room rent cap adjustment 15000.00",
        "Co-payment (10 percent) 23600.00",
        "Other adjustment - no clause identified 14000.00",
        "Settlement paid by insurer: Rs 198400.00",
        "This synthetic statement is not an actual insurer communication.",
    ])

    create_document(db, case, policyholder.id, "synthetic-policy.pdf", policy, "policy")
    create_document(db, case, policyholder.id, "synthetic-itemised-bill.pdf", bill, "itemized_bill")
    create_document(db, case, policyholder.id, "synthetic-discharge-summary.pdf", discharge, "discharge_summary")
    create_document(db, case, policyholder.id, "synthetic-preauth.pdf", preauth, "preauth")
    # Demo schedule values above were reviewed against the synthetic policy wording.
    case.policy_terms_confirmed = True

    # The synthetic case is pre-reviewed to let judges explore the complete flow immediately.
    lines = db.query(BillLine).filter(BillLine.case_id == case.id).all()
    for line in lines:
        if line.category == "non_medical":
            line.review_status = "excluded"
            line.review_note = "Synthetic case review: policy exclusion passage retrieved; item/category checked for this demo."
        else:
            line.review_status = "admissible"
            line.review_note = "Synthetic case review: marked potentially admissible for calculation demonstration; not a real claim determination."
        line.reviewed_by = reviewer.id
    run_coverage_analysis(db, case)
    estimate = calculate_estimate(db, case, reviewer.id)

    settlement_doc = create_document(db, case, policyholder.id, "synthetic-settlement.pdf", settlement, "settlement")
    settlement_obj = db.query(Settlement).filter(Settlement.case_id == case.id, Settlement.document_id == settlement_doc.id).first()
    if settlement_obj:
        reconcile_settlement(db, case, settlement_obj, reviewer.id)
    case.status = "settlement_review"
    db.add(TimelineEvent(case_id=case.id, actor_id=reviewer.id, action="demo_seeded",
                         summary="Synthetic demonstration case prepared",
                         detail=f"{len(lines)} reviewed bill lines; estimate ₹{estimate['insurer_estimate']}; settlement reconciled."))
    db.commit()
