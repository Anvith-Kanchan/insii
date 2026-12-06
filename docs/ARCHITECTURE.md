# Architecture

## Initial deployment shape

```mermaid
flowchart LR
  U[Policyholder / Reviewer] --> WEB[Web client]
  WEB --> API[Typed application API]
  API --> AUTH[Authentication and case ACL]
  API --> DB[(PostgreSQL)]
  API --> OBJ[(Encrypted object storage)]
  API --> JOB[Background job queue]
  JOB --> PARSE[PDF parser / OCR workers]
  PARSE --> FACTS[Validated structured facts]
  FACTS --> DB
  DB --> RET[Hybrid policy retrieval]
  RET --> RULES[Deterministic rule and calculation engine]
  RULES --> LEDGER[Claim calculation ledger]
  LEDGER --> VERIFY[Settlement reconciliation]
  VERIFY --> REVIEW[Human review and grievance draft]
  REVIEW --> DB
```

## Core service boundaries

1. **Case service:** case lifecycle, users, roles, claim metadata and status.
2. **Document service:** upload validation, checksum, malware scanning hook, encrypted storage and retention.
3. **Parsing service:** native text/table extraction; OCR/layout fallback; page and bounding-box provenance.
4. **Fact validation service:** strict schemas, confidence, source span, user correction and conflict detection.
5. **Policy retrieval service:** policy-version scoping, lexical + vector search, metadata filters and citations.
6. **Rules engine:** versioned deterministic coverage and monetary calculations.
7. **Settlement reconciliation:** compare estimate, claimed amount and insurer disposition.
8. **Grievance service:** evidence-linked draft, editable text, approval and export.
9. **Audit service:** append-only record of important actions and rule/model versions.

## Data flow

An uploaded file is quarantined and validated before parsing. The parser emits candidate facts with page/region references. The user confirms high-impact fields. Policy clauses are indexed only within the relevant policy and endorsement versions. The rules engine consumes confirmed facts and explicit policy rules; it does not ask an LLM to calculate money. Outputs are a ledger of additions, subtractions, caps and unresolved checks. Settlement statements are parsed into a separate set of insurer decisions and reconciled without overwriting the estimate. A reviewer can accept, amend or reject each issue with a reason.

## Technology selection hypothesis

- Web: TypeScript + Next.js, selected for mature routing, typed UI and deployment options.
- API/domain engine: Python + FastAPI + Pydantic for document/ML ecosystem and schema-first boundaries.
- Database: PostgreSQL; relational constraints for money/case state; pgvector only where semantic retrieval has measured benefit.
- Document parsing: PyMuPDF or equivalent for native text, OpenDataLoader/Docling evaluation for structure, OCR fallback (PaddleOCR/Tesseract according to deployment).
- Background jobs: start with a durable task queue appropriate to hosting; do not add Kafka unless measured workload warrants it.
- Storage: private object storage with encryption and short-lived signed URLs.

This is a proposal, not a claim that these dependencies have been benchmarked or implemented. Pin compatible versions during implementation and include lockfiles.

## Resilience

- Parsing failure creates a retry/review task; it does not discard the source document.
- AI failure leaves confirmed facts, clause search and deterministic calculations available.
- LLM JSON is validated against strict schemas and rejected on invalid output.
- Every rule execution is replayable from input facts, policy version and rule version.
