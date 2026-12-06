from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.claim_engine import ClaimInputs, estimate_claim


def make_inputs(**overrides):
    data = {
        "lines": [
            {"id": "room", "description": "Room charges", "amount": "50000.00", "potentially_admissible": True, "evidence_ref": "bill:p2:r1"},
            {"id": "pharmacy", "description": "Pharmacy", "amount": "20000.00", "potentially_admissible": True, "evidence_ref": "bill:p3:r4"},
            {"id": "personal", "description": "Personal comfort items", "amount": "5000.00", "potentially_admissible": False},
        ],
        "sum_insured_remaining": "100000.00",
        "deductible": "5000.00",
        "copay_rate": "0.10",
        "admissible_sublimit": "60000.00",
    }
    data.update(overrides)
    return ClaimInputs.model_validate(data)


def test_reproducible_estimate_and_customer_liability():
    result = estimate_claim(make_inputs())
    assert result.gross_expenses == Decimal("75000.00")
    assert result.non_admissible == Decimal("5000.00")
    assert result.admissible_before_caps == Decimal("70000.00")
    assert result.admissible_after_sublimit == Decimal("60000.00")
    assert result.deductible_applied == Decimal("5000.00")
    assert result.copay_applied == Decimal("5500.00")
    assert result.insurer_estimate == Decimal("49500.00")
    assert result.customer_liability == Decimal("25500.00")
    assert result.ledger[-1].running_total == Decimal("25500.00")


def test_deductible_cannot_make_payable_negative():
    result = estimate_claim(make_inputs(deductible="999999.00"))
    assert result.insurer_estimate == Decimal("0.00")
    assert result.deductible_applied == Decimal("60000.00")


def test_copay_zero_and_full_rate_boundaries():
    zero = estimate_claim(make_inputs(copay_rate="0"))
    full = estimate_claim(make_inputs(copay_rate="1"))
    assert zero.insurer_estimate == Decimal("55000.00")
    assert full.insurer_estimate == Decimal("0.00")


def test_duplicate_line_ids_are_rejected():
    with pytest.raises(ValidationError):
        make_inputs(lines=[
            {"id": "same", "description": "A", "amount": "1", "potentially_admissible": True},
            {"id": "same", "description": "B", "amount": "2", "potentially_admissible": True},
        ])


def test_negative_money_is_rejected():
    with pytest.raises(ValidationError):
        make_inputs(deductible="-1")


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        make_inputs(unreviewed_magic_coverage_flag=True)
