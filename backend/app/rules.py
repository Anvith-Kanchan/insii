"""Transparent, versioned-by-code coverage review and settlement arithmetic."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.orm import Session

from .models import (BillLine, ClaimCase, Discrepancy, GrievanceDraft, LedgerEntry, PolicyClause,
                     RuleEvaluation, Settlement, SettlementLine, TimelineEvent)
from .retrieval import search_clauses

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def money(value: Decimal | int | str | None) -> Decimal:
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def run_coverage_analysis(db: Session, case: ClaimCase) -> list[RuleEvaluation]:
    results: list[RuleEvaluation] = []
    db.query(RuleEvaluation).filter(RuleEvaluation.case_id == case.id).delete(synchronize_session=False)
    mark_grievance_stale(db, case)
    lines = db.query(BillLine).filter(BillLine.case_id == case.id).order_by(BillLine.created_at).all()
    for line in lines:
        query = f"{line.category.replace('_', ' ')} {line.description} policy coverage exclusions limits"
        hits = search_clauses(db, case.id, query, limit=5)
        best = hits[0] if hits else None
        matched = best.clause if best else None
        clause_text = (matched.title + " " + matched.body).lower() if matched else ""
        terms = [t for t in line.description.lower().split() if len(t) > 3]
        direct_overlap = sum(1 for t in terms if t in clause_text)
        if matched and matched.clause_type == "exclusion" and direct_overlap:
            outcome = "possible_exclusion"
            proposed = "excluded_candidate"
            rationale = "A retrieved exclusion clause shares terms with this bill line. Confirm that the exact item and circumstances fall within the clause before marking it excluded."
        elif line.category == "room_rent" and case.room_rent_limit_per_day is not None:
            outcome = "policy_limit_found"
            proposed = "limited_candidate"
            rationale = f"A room-rent limit of ₹{money(case.room_rent_limit_per_day):,.2f}/day is recorded in the case settings. Verify the source clause and applicable room category."
        elif matched and matched.clause_type in {"coverage", "benefit"}:
            outcome = "coverage_clause_retrieved"
            proposed = "potentially_covered"
            rationale = "A coverage/benefit passage was retrieved. This is a retrieval lead, not a confirmed coverage decision. Check exclusions, waiting periods, limits and endorsements."
        else:
            outcome = "human_review"
            proposed = "human_review"
            rationale = "No sufficiently specific policy provision was established by retrieval. A human reviewer must inspect the policy and supporting medical evidence."
        line.suggested_status = proposed
        evaluation = RuleEvaluation(case_id=case.id, bill_line_id=line.id, outcome=outcome,
                                    rationale=rationale, matched_clause_id=matched.id if matched else None,
                                    retrieval_score=Decimal(str(best.score if best else 0)), reviewed=False)
        db.add(evaluation)
        results.append(evaluation)
    db.flush()
    return results



def mark_grievance_stale(db: Session, case: ClaimCase) -> None:
    """Keep prior drafts as history, but flag them when source facts have changed."""
    db.query(GrievanceDraft).filter(
        GrievanceDraft.case_id == case.id, GrievanceDraft.status != "stale"
    ).update({GrievanceDraft.status: "stale"}, synchronize_session=False)


def invalidate_estimate(db: Session, case: ClaimCase) -> None:
    """Invalidate a cached calculation whenever a material input changes."""
    if case.estimate_json is not None or case.estimated_payable is not None:
        case.estimate_json = None
        case.estimated_payable = None
        case.estimated_customer_liability = None
        db.query(LedgerEntry).filter(LedgerEntry.case_id == case.id).delete(synchronize_session=False)
        if case.status in {"estimate_ready", "settlement_review", "grievance_ready"}:
            case.status = "documents_ready"
    # A grievance is tied to the exact evidence and calculation snapshot from which it
    # was generated. Retain its history, but make it visibly stale after an input changes.
    mark_grievance_stale(db, case)

def calculate_estimate(db: Session, case: ClaimCase, actor_id: str) -> dict:
    lines = db.query(BillLine).filter(BillLine.case_id == case.id).all()
    if not lines:
        raise ValueError("Upload and extract an itemised hospital bill before estimating a claim")
    pending = [line for line in lines if line.review_status == "needs_review"]
    if pending:
        raise ValueError(f"Review all {len(pending)} unreviewed bill line(s) before calculating an estimate")
    if not case.policy_terms_confirmed:
        raise ValueError("Confirm the policy limits and cost-sharing inputs before calculating an estimate")

    gross = money(sum((money(line.amount) for line in lines), ZERO))
    excluded = money(sum((money(line.amount) for line in lines if line.review_status == "excluded"), ZERO))
    covered_lines = [line for line in lines if line.review_status == "admissible"]
    admissible = money(sum((money(line.amount) for line in covered_lines), ZERO))

    adjusted = ZERO
    room_reduction = ZERO
    room_cap_total = money((case.room_rent_limit_per_day or ZERO) * Decimal(max(1, case.hospital_days)))
    for line in covered_lines:
        line_amount = money(line.amount)
        if line.category == "room_rent" and case.room_rent_limit_per_day is not None:
            allowed = min(line_amount, room_cap_total)
            room_reduction += line_amount - allowed
            adjusted += allowed
        else:
            adjusted += line_amount
    room_reduction = money(room_reduction)
    adjusted = money(adjusted)

    sublimit_reduction = ZERO
    if case.aggregate_sublimit is not None:
        after_sublimit = min(adjusted, money(case.aggregate_sublimit))
        sublimit_reduction = money(adjusted - after_sublimit)
    else:
        after_sublimit = adjusted

    sum_insured_cap = money(case.remaining_sum_insured)
    after_sum_insured = min(after_sublimit, sum_insured_cap)
    sum_insured_reduction = money(after_sublimit - after_sum_insured)
    deductible = min(money(case.deductible), after_sum_insured)
    after_deductible = money(after_sum_insured - deductible)
    copay_rate = Decimal(str(case.copay_rate or 0))
    if copay_rate < 0 or copay_rate > 1:
        raise ValueError("Co-payment rate must be between 0% and 100%")
    copay = money(after_deductible * copay_rate)
    insurer_payable = money(after_deductible - copay)
    customer_liability = money(gross - insurer_payable)

    ledger_data = []
    current = gross
    def entry(kind: str, label: str, delta: Decimal, explanation: str, source: str | None = None):
        nonlocal current
        before = current
        current = money(current + delta)
        ledger_data.append({"sequence": len(ledger_data) + 1, "entry_type": kind, "label": label,
                            "amount": str(money(delta)), "before_value": str(before),
                            "after_value": str(current), "explanation": explanation, "source_ref": source})

    entry("gross", "Total submitted hospital expenses", ZERO,
          "Sum of extracted bill lines. Each line retains its source document and page reference.")
    entry("excluded", "Human-reviewed excluded items", -excluded,
          "Only items explicitly marked excluded by a reviewer are removed; suggested classifications are never applied automatically.")
    entry("room_rent_limit", "Room-rent limit adjustment", -room_reduction,
          f"Room-rent line(s) are limited to ₹{money(case.room_rent_limit_per_day or ZERO):,.2f} per day for {max(1, case.hospital_days)} day(s). This calculation does not apply proportionate deductions to associated charges.")
    entry("aggregate_sublimit", "Aggregate sub-limit adjustment", -sublimit_reduction,
          "Explicit aggregate sub-limit recorded in the confirmed case policy settings." if case.aggregate_sublimit is not None else "No aggregate sub-limit configured.")
    entry("sum_insured", "Remaining sum-insured cap", -sum_insured_reduction,
          f"Remaining sum insured available in case settings: ₹{sum_insured_cap:,.2f}.")
    entry("deductible", "Deductible applied", -deductible,
          "Deductible applied after the recorded caps in this transparent calculation profile.")
    entry("copay", "Policyholder co-payment", -copay,
          f"{(copay_rate * 100):.2f}% applied after deductible, according to the confirmed case setting.")
    # Final balances are explicit reconciliation rows rather than another arithmetic deduction.
    ledger_data.append({"sequence": len(ledger_data) + 1, "entry_type": "insurer_payable",
                        "label": "Estimated insurer contribution", "amount": str(insurer_payable),
                        "before_value": str(after_deductible), "after_value": str(insurer_payable),
                        "explanation": "Estimated amount payable by insurer under the supplied and human-confirmed calculation inputs.", "source_ref": None})
    ledger_data.append({"sequence": len(ledger_data) + 1, "entry_type": "customer_liability",
                        "label": "Estimated customer liability", "amount": str(customer_liability),
                        "before_value": str(gross), "after_value": str(customer_liability),
                        "explanation": "Gross submitted expenses less estimated insurer contribution. Includes excluded charges and cost sharing.", "source_ref": None})

    db.query(LedgerEntry).filter(LedgerEntry.case_id == case.id).delete(synchronize_session=False)
    for item in ledger_data:
        db.add(LedgerEntry(case_id=case.id, **item))
    estimate = {
        "currency": case.currency, "gross_expenses": str(gross), "excluded_amount": str(excluded),
        "admissible_before_limits": str(admissible), "room_rent_reduction": str(room_reduction),
        "aggregate_sublimit_reduction": str(sublimit_reduction), "sum_insured_reduction": str(sum_insured_reduction),
        "deductible_applied": str(deductible), "copay_applied": str(copay),
        "insurer_estimate": str(insurer_payable), "customer_liability": str(customer_liability),
        "ledger": ledger_data,
        "calculation_profile": "insii-linear-v1",
        "assumptions": [
            "Each bill line classification was explicitly confirmed by a human reviewer.",
            "Room-rent cap is applied only to the room-rent line; proportionate deductions are not inferred.",
            "The configured deductible and co-payment ordering must be checked against the actual policy wording.",
            "No missing limit, exclusion, waiting period or endorsement was inferred by the calculation engine."
        ]
    }
    case.estimate_json = estimate
    case.estimated_payable = insurer_payable
    case.estimated_customer_liability = customer_liability
    case.status = "estimate_ready"
    db.add(TimelineEvent(case_id=case.id, actor_id=actor_id, action="estimate_calculated",
                         summary="A reproducible claim estimate was calculated", detail=f"Insurer estimate: ₹{insurer_payable:,.2f}"))
    db.flush()
    return estimate


def reconcile_settlement(db: Session, case: ClaimCase, settlement: Settlement, actor_id: str) -> list[Discrepancy]:
    if case.estimated_payable is None:
        raise ValueError("Calculate an estimate before verifying an insurer settlement")
    lines = db.query(SettlementLine).filter(SettlementLine.settlement_id == settlement.id).all()
    mark_grievance_stale(db, case)
    from .retrieval import search_clauses
    for line in lines:
        hits = search_clauses(db, case.id, line.label + " " + line.reason_text, 4)
        best = hits[0] if hits else None
        line.matched_clause_id = best.clause.id if best else None
        line.evidence_status = "clause_found" if best and best.score >= 0.45 else "needs_explanation"
    db.flush()
    db.query(Discrepancy).filter(Discrepancy.case_id == case.id).delete(synchronize_session=False)
    discrepancies: list[Discrepancy] = []
    if settlement.approved_amount is None:
        raise ValueError("Settlement statement did not contain an identifiable approved/payable amount")
    actual = money(settlement.approved_amount)
    expected = money(case.estimated_payable)
    delta = money(actual - expected)
    if abs(delta) >= CENT:
        classification = "lower_than_estimate" if delta < 0 else "higher_than_estimate"
        discrepancy = Discrepancy(
            case_id=case.id, kind="amount_variance", title="Actual settlement differs from Insii estimate",
            amount=delta, classification=classification,
            explanation=(f"The insurer statement shows ₹{actual:,.2f}; the estimate based on reviewed inputs is ₹{expected:,.2f}. "
                         "This variance is not proof of an incorrect decision. Compare every settlement line with the policy version, endorsements and supporting records."),
            evidence_refs=[f"document:{settlement.document_id}"], status="open")
        db.add(discrepancy); discrepancies.append(discrepancy)
    for line in lines:
        if line.evidence_status == "needs_explanation":
            discrepancy = Discrepancy(
                case_id=case.id, kind="deduction_without_specific_clause", title=f"Request a clause-specific explanation: {line.label}",
                amount=money(line.amount), classification="unresolved_reason",
                explanation=(f"The settlement lists ₹{money(line.amount):,.2f} for '{line.label}', but policy retrieval did not find a sufficiently specific supporting clause. "
                             "Ask the insurer to identify the exact policy wording and calculation. This is an unresolved evidence gap, not a finding of wrongdoing."),
                evidence_refs=[f"document:{settlement.document_id}", f"settlement_line:{line.id}"], status="open")
            db.add(discrepancy); discrepancies.append(discrepancy)
    case.actual_payable = actual
    case.status = "settlement_review"
    db.add(TimelineEvent(case_id=case.id, actor_id=actor_id, action="settlement_reconciled",
                         summary="Insurer settlement compared with estimate",
                         detail=f"Actual: ₹{actual:,.2f}; estimate: ₹{expected:,.2f}; variance: ₹{delta:,.2f}"))
    db.flush()
    return discrepancies
