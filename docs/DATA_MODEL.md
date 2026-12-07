# Logical data model

## Entities

- **User:** email, display name, password hash, role and active state.
- **ClaimCase:** owner, claim number, insurer, claim type/status, masked policy identifier, dates, monetary settings, latest estimate and actual settlement amount.
- **Document:** case, uploader, original safe filename, private storage key, document type, MIME, SHA-256, size, page count, parse state and extracted text.
- **ExtractedFact:** case/document/page, field name/value, extraction confidence, evidence excerpt and checked flag.
- **PolicyClause:** case/document/page, section reference, heading/title, body, clause type, excerpt and extraction confidence.
- **BillLine:** case/document/page, description/category, amount, original evidence, proposed status and human review status/actor/time.
- **RuleEvaluation:** case/bill line, suggested outcome/rationale, matched clause, relevance score and review state.
- **LedgerEntry:** case, calculation sequence, entry type, amount/delta, before/after balance, explanation and optional source ref.
- **Settlement:** case/document, claimed and approved amount, statement identifier.
- **SettlementLine:** settlement, label/amount/reason/page, matched clause and evidence state.
- **Discrepancy:** case, issue kind, title/amount/classification/explanation/evidence refs/status.
- **GrievanceDraft:** case, version, editable content, lifecycle status and creator.
- **TimelineEvent:** case, actor, action, summary/detail and timestamp.

## Money

Amounts use `Decimal` in Python and fixed-precision SQL `NUMERIC(14,2)` in persistence. The app does not use binary floating-point for claim arithmetic. Currency is carried by the case; the initial UI/calculator is INR-first.

## Provenance contract

Document-derived fields retain the document ID, page number and evidence excerpt. Documents retain a SHA-256 content checksum, page count and extraction method. Derived calculations preserve the reviewed bill lines, rule profile and ledger details. Retrieval results retain the matched policy clause ID and page/source document association.

## Known model limitations

Policy schedule/wording/endorsement are all represented as uploaded policy documents and clauses, but an explicit version graph and effective-date precedence are not yet implemented. Reviewer actions are captured in timeline and review fields, but audit events are not cryptographically immutable. There is no separate consent ledger or configurable deletion/retention scheduler yet.
