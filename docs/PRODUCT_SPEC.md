# Product specification

## Product statement

Insii is a health-insurance claim intelligence and resolution workspace. It turns scattered policy and claim records into a reviewable evidence chain, reproducible claim estimate, settlement comparison and editable grievance preparation workflow.

## Users

### Policyholder / family caregiver
- Create an account and claim case.
- Submit policy, itemised bill, discharge summary, pre-authorisation and insurer communications.
- Inspect extracted facts, bill lines and original evidence pages.
- Correct/confirm extracted facts and bill classifications.
- Understand the estimate arithmetic and compare it with insurer settlement.
- Prepare an editable grievance draft and retain the case history.

### Claims reviewer
- Inspect cases in the reviewer queue.
- Review classifications, evidence references and policy retrieval leads.
- Record a reviewer note in the case timeline.
- Retain accountable human review rather than delegate adjudication to a model.

## Implemented P0 journey

1. Authenticate and create a claim case.
2. Upload PDF, DOCX or UTF-8 text documents.
3. Validate extension, file signature/package, size, page count and duplicate checksum.
4. Extract text and page references; OCR image-only PDF pages when the native text layer is insufficient and Tesseract is available.
5. Extract candidate policy facts, policy clauses, bill lines and settlement rows.
6. Search case-scoped policy clauses using SQLite FTS5/BM25, PostgreSQL full-text search or lexical fallback.
7. Present coverage suggestions as review leads. The user must explicitly classify every bill line.
8. Confirm policy settings and calculate a deterministic estimate.
9. Compare settlement amount and deduction labels with the estimate and policy clauses.
10. Draft an editable grievance that states evidence gaps rather than alleging wrongdoing.
11. Track status, timeline, and user/reviewer actions.

## Important distinctions

- Extracted values are candidates, not verified contract facts.
- A user marking a fact as checked is a review record, not an automatic update of policy settings.
- Retrieval scores are relevance ordering indicators, not probabilities of coverage.
- `potentially_admissible` is not a promise that the insurer must pay.
- An estimate variance does not prove a claim was wrongly processed.
- A deduction without a retrieved clause is an unresolved evidence question, not proof of illegality or fraud.

## Current calculation profile

`insii-linear-v1` applies reviewed bill-line classifications, room-rent cap to the room-rent line only, configured aggregate limit, remaining sum insured, deductible and co-payment in a clearly displayed order. It intentionally does not implement insurer-specific proportionate deductions, ICU room-category links, package logic, restoration benefits, floater sharing, condition-specific sub-limits or every exclusion/waiting-period combination. It is a transparent example engine, not a universal policy interpreter.

## Prioritisation

### P0 — implemented in MVP
- Claim case, document upload, parsing and source provenance.
- Policy clause retrieval and fact review.
- Human-reviewed bill lines and reproducible estimate ledger.
- Settlement import/reconciliation and discrepancy flags.
- Editable grievance draft and claim timeline.
- Reviewer queue and notes.
- Case-level access control, session authentication and CSRF.

### P1 — partly implemented / next
- Clause versioning and endorsement effective-date precedence.
- Full reviewer decision record per discrepancy, beyond reviewer notes.
- Evidence graph export with page coordinates and immutable content hashes.
- Asynchronous document processing and resumable retries.
- Full Indian policy rule taxonomy and adjudication-specific arithmetic.

### P2 — future
- RapidOCR evaluation, multilingual OCR and advanced table layout extraction.
- RAG evaluation corpus with independent annotated policies/bills and relevance metrics.
- Secure family delegation, signed evidence bundle, insurer/TPA integrations.
- Background processing queues and Redis-backed distributed rate limiting.

### P3 — future
- Insurer/TPA integration APIs, multi-claim analytics, regional-language assistance, and a supervised reviewer feedback loop.

## Acceptance criteria in current MVP

- A synthetic case completes upload → extraction → policy search → review → estimate → settlement comparison → grievance draft.
- Each extracted fact, bill line, policy clause and settlement row retains page/source information.
- All monetary arithmetic uses Decimal/fixed precision and produces a ledger.
- Policyholder account registration cannot choose a privileged role.
- Case routes enforce owner or reviewer access; CSRF protects browser write routes.
- Invalid uploads and unsupported documents fail with useful messages.
- Optional AI is not required for the workflow and cannot set claim classifications or calculate money.
- Automated tests cover the workflow, upload parsing/OCR, retrieval smoke set, access control and stale-result invalidation.
