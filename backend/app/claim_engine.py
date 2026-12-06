"""Deterministic illustrative claim calculator.

This engine does not determine legal coverage. It applies only explicitly supplied,
reviewed inputs and a transparent ordering of arithmetic adjustments. Policy
interpretation and ambiguous clause resolution must happen in a separate review step.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


Money = Annotated[Decimal, Field(ge=Decimal("0"), max_digits=14, decimal_places=2)]
Rate = Annotated[Decimal, Field(ge=Decimal("0"), le=Decimal("1"), max_digits=5, decimal_places=4)]


class LedgerKind(StrEnum):
    GROSS = "gross"
    NON_ADMISSIBLE = "non_admissible"
    SUBLIMIT = "sublimit"
    DEDUCTIBLE = "deductible"
    COPAY = "copay"
    INSURER_PAYABLE = "insurer_payable"
    CUSTOMER_LIABILITY = "customer_liability"


class ChargeLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=300)
    amount: Money
    potentially_admissible: bool
    evidence_ref: str | None = Field(default=None, max_length=300)


class ClaimInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    lines: list[ChargeLine] = Field(min_length=1, max_length=500)
    sum_insured_remaining: Money
    deductible: Money = Decimal("0.00")
    copay_rate: Rate = Decimal("0.0000")
    admissible_sublimit: Money | None = None

    @model_validator(mode="after")
    def unique_line_ids(self) -> "ClaimInputs":
        ids = [line.id for line in self.lines]
        if len(ids) != len(set(ids)):
            raise ValueError("charge line IDs must be unique")
        return self


class LedgerEntry(BaseModel):
    sequence: int
    kind: LedgerKind
    label: str
    amount: Decimal
    running_total: Decimal
    explanation: str
    source_refs: list[str] = Field(default_factory=list)


class ClaimEstimate(BaseModel):
    currency: str
    gross_expenses: Decimal
    non_admissible: Decimal
    admissible_before_caps: Decimal
    sublimit_reduction: Decimal
    admissible_after_sublimit: Decimal
    deductible_applied: Decimal
    amount_after_deductible: Decimal
    copay_applied: Decimal
    insurer_estimate: Decimal
    customer_liability: Decimal
    ledger: list[LedgerEntry]
    assumptions: list[str]
    limitations: list[str]


def q(value: Decimal) -> Decimal:
    """Round to paise using explicit half-up rounding."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def estimate_claim(inputs: ClaimInputs) -> ClaimEstimate:
    """Calculate an estimate from pre-reviewed line classifications and contract inputs."""
    gross = q(sum((line.amount for line in inputs.lines), Decimal("0.00")))
    admissible = q(sum((line.amount for line in inputs.lines if line.potentially_admissible), Decimal("0.00")))
    non_admissible = q(gross - admissible)

    cap = inputs.admissible_sublimit if inputs.admissible_sublimit is not None else admissible
    after_sublimit = min(admissible, cap)
    after_sum_insured = min(after_sublimit, inputs.sum_insured_remaining)
    sublimit_reduction = q(admissible - after_sum_insured)

    deductible_applied = min(inputs.deductible, after_sum_insured)
    after_deductible = q(after_sum_insured - deductible_applied)
    copay_applied = q(after_deductible * inputs.copay_rate)
    insurer = q(after_deductible - copay_applied)
    customer = q(gross - insurer)

    ledger: list[LedgerEntry] = []

    def add(kind: LedgerKind, label: str, amount: Decimal, explanation: str,
            refs: list[str] | None = None, running_total: Decimal = Decimal("0.00")) -> None:
        ledger.append(LedgerEntry(sequence=len(ledger) + 1, kind=kind, label=label,
            amount=q(amount), running_total=q(running_total), explanation=explanation,
            source_refs=refs or []))

    add(LedgerKind.GROSS, "Gross hospital expenses", gross, "Sum of all supplied bill lines.",
        [x.evidence_ref for x in inputs.lines if x.evidence_ref], gross)
    add(LedgerKind.NON_ADMISSIBLE, "Lines marked not potentially admissible", -non_admissible,
        "Uses the reviewed line classification supplied to the engine; this is not an automated policy decision.",
        running_total=admissible)
    add(LedgerKind.SUBLIMIT, "Aggregate policy cap and remaining sum insured", -sublimit_reduction,
        "Reduction from the explicit cap and remaining sum insured inputs.", running_total=after_sum_insured)
    add(LedgerKind.DEDUCTIBLE, "Deductible applied", -deductible_applied,
        "Deductible cannot reduce the post-cap amount below zero.", running_total=after_deductible)
    add(LedgerKind.COPAY, "Co-payment applied", -copay_applied,
        "Copay rate applied to the post-deductible amount.", running_total=insurer)
    add(LedgerKind.INSURER_PAYABLE, "Estimated insurer contribution", insurer,
        "Net amount after the supplied adjustments.", running_total=insurer)
    add(LedgerKind.CUSTOMER_LIABILITY, "Estimated customer liability", customer,
        "Gross expenses minus estimated insurer contribution.", running_total=customer)

    limitations = [
        "This is an illustrative calculation profile, not an interpretation of an insurance contract.",
        "Actual policies may apply room-category proportionate deductions, per-item sublimits, disease caps, restoration rules, waiting periods, exclusions, package rules or different adjustment ordering.",
        "Only reviewed facts and explicitly supplied limits are used; missing policy facts are not inferred.",
    ]
    assumptions = [
        "All amounts are in the stated currency and already normalised to two decimal places.",
        "Potential-admissibility flags were supplied by a human-reviewed upstream process.",
        "Copayment applies after deductible and caps in this calculation profile; verify this order against the policy.",
    ]
    return ClaimEstimate(currency=inputs.currency, gross_expenses=gross, non_admissible=non_admissible,
        admissible_before_caps=admissible, sublimit_reduction=sublimit_reduction,
        admissible_after_sublimit=after_sum_insured, deductible_applied=deductible_applied,
        amount_after_deductible=after_deductible, copay_applied=copay_applied,
        insurer_estimate=insurer, customer_liability=customer, ledger=ledger,
        assumptions=assumptions, limitations=limitations)
