# Data model (logical)

## Core entities

- **User** — identity and account state.
- **Case** — owner, participants, claim type, insurer, policy reference, status and timestamps.
- **CaseGrant** — user, case, role, granted-by, expiry and revocation state.
- **Document** — case, type, original filename, object key, checksum, MIME, size, page count, status, retention date.
- **PageArtifact** — document, page index, image reference and parser version.
- **ExtractedFact** — case/document/page, field path, candidate value, normalised value, confidence, source coordinates, validation state and reviewer.
- **PolicyVersion** — policy identifier, schedule version, wording version, endorsements and effective dates.
- **PolicyClause** — policy version, clause path, text, page, coordinates and retrieval metadata.
- **BillLine** — source document/page, description, quantity, rate, gross amount, category and user-confirmed state.
- **RuleDefinition** — versioned deterministic rule, scope, required inputs and source basis.
- **RuleEvaluation** — case, bill line, rule version, input snapshot, result, explanation and evidence references.
- **LedgerEntry** — amount in paise, currency, operation, reason, source references and calculation sequence.
- **SettlementLine** — insurer stated amount, deduction, reason text and statement citation.
- **Discrepancy** — expected vs actual, classification, rationale, confidence and review state.
- **GrievanceDraft** — editable content, evidence links, revision history and user approval.
- **TimelineEvent** — actor, action, timestamp and details.
- **AuditEvent** — append-only security and business event.

## Monetary rules

Persist INR values as integer paise or a fixed-precision decimal; never binary floating point. The engine must make rounding policy explicit and test boundaries. Preserve the source amount and normalised amount, and never silently convert an unreadable/ambiguous amount.

## Provenance contract

Each extracted or derived value must carry:
- source document ID and document checksum;
- page index and optional bounding box;
- extraction/parser version;
- confirmed-by and confirmation timestamp where human reviewed;
- derivation references for computed values.

## Evidence graph

A grievance point must link to a discrepancy. A discrepancy must link to a settlement line and expected ledger entries. A ledger entry links to its rule evaluation. The evaluation links to explicit policy clauses and confirmed facts. This makes the full chain inspectable and exportable.
