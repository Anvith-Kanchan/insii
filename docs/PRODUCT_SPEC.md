# Product specification

## Product thesis

Insii should make a health-insurance claim explainable at the level of a rupee, source document and policy clause. The user should be able to audit why a number appears, where an interpretation came from, and which missing fact could change the outcome.

## Users

### Policyholder / family caregiver
Needs to understand cover, estimated payout, actual deductions, next evidence to gather and how to raise a grievance.

### Claims reviewer
Needs a structured case file, comparable evidence, policy citations, calculation trace, uncertainty flags and an auditable decision record.

## P0 — complete claim review journey

- Case creation with claim type, insurer, policy identifier (masked in UI) and dates.
- Multiple-document upload with validation, checksum and classification.
- Native PDF text extraction and scanned-page OCR fallback.
- Human review of extracted policy schedule, limits, waiting periods, exclusions, co-pay, deductible, room category and bill line items.
- Policy clause retrieval with page/section citations and exact text excerpts.
- Deterministic claim calculation with each adjustment recorded as a ledger entry.
- Settlement letter ingestion and line-by-line reconciliation against submitted and estimated values.
- Evidence bundle and editable grievance draft with claims linked to sources.
- Timeline, pending actions and immutable audit history.

## P1 — differentiation

- Evidence graph linking BillLine → ExtractedFact → PolicyClause → RuleEvaluation → SettlementAdjustment → GrievancePoint.
- Confidence-aware review queue: unreadable evidence, conflicting values, ambiguous clauses and missing endorsements.
- Clause version awareness: policy schedule, wording, endorsements and effective dates are distinct.
- Reviewer comparison workspace and decision annotations.
- Document completeness check against policy-specific and claim-specific requirements.

## P2 — advanced

- Table-aware extraction with bounding boxes and page coordinates.
- Hybrid lexical/vector retrieval plus reranking.
- Duplicate invoice detection and arithmetic anomalies.
- Multi-document entity resolution (patient, dates, hospital, policy number).
- Deterministic replay of all calculations when a fact or rule changes.

## P3 — future

- Insurer/TPA workflow integrations.
- Secure family delegation and assisted claim filing.
- Regional-language document support.
- Claim portfolio analytics for reviewer teams.

## Non-goals

- Do not adjudicate claims automatically.
- Do not declare illegality, fraud or guaranteed coverage.
- Do not infer a clause that is absent from the actual policy version.
- Do not send grievances or submit claims without explicit user approval.
- Do not scrape private insurer systems.

## Acceptance criteria

- Every computed amount has a reproducible calculation trace.
- Every rule evaluation shows inputs, policy citation, rule version and outcome.
- Unknown/missing values remain unknown; they are never silently defaulted.
- AI output is schema-validated and reviewable before becoming a case fact.
- The workflow remains usable with AI disabled.
- A user can export a complete evidence bundle and review/edit the grievance draft.
