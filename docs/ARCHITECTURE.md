# Architecture

## Current architecture

```mermaid
flowchart TB
  P[Policyholder] --> UI[FastAPI + Jinja workspace]
  R[Claims reviewer] --> UI
  UI --> AUTH[Session auth / CSRF / case ACL]
  UI --> CASE[Case and timeline services]
  UI --> DOC[Upload and document service]
  DOC --> VALID[Signature, size, duplicate and archive checks]
  VALID --> PARSE[PyMuPDF / DOCX / TXT / OCR fallback]
  PARSE --> STRUCT[Facts, clauses, bill lines, settlement rows]
  STRUCT --> DB[(SQLite or PostgreSQL)]
  STRUCT --> INDEX[SQLite FTS5 or PostgreSQL tsvector]
  INDEX --> REVIEW[Human review of bill lines]
  REVIEW --> RULES[Decimal claim calculation]
  RULES --> LEDGER[Calculation ledger]
  LEDGER --> SETTLE[Settlement reconciliation]
  SETTLE --> GRIEVE[Evidence-linked grievance draft]
  AI[Optional external AI] -. explicit consent + de-identified context .-> UI
```

## Runtime and technology

- **Web/API:** FastAPI, server-rendered Jinja templates, minimal JavaScript and static CSS.
- **Domain validation:** Pydantic and SQLAlchemy 2.x.
- **Database:** SQLite for zero-configuration demo; PostgreSQL for multi-user deployment. Alembic owns schema changes.
- **PDF:** PyMuPDF native text and table extraction; Tesseract OCR fallback for pages with insufficient text.
- **DOCX:** python-docx paragraphs and tables, preceded by ZIP package size/entry-count checks.
- **Retrieval:** SQLite FTS5/BM25; PostgreSQL `tsvector`/`ts_rank_cd` with an expression GIN index; lexical fallback on database/search errors.
- **Money:** Python `Decimal`, SQL fixed-precision `NUMERIC`, explicit two-decimal rounding.
- **Optional AI:** OpenAI-compatible Chat Completions protocol; consent required; output schema and cited clause IDs validated; no tool use or arithmetic authority.

## Main service boundaries

- `config.py`: environment settings.
- `database.py`, `models.py`, `migrations/`: persistence and schema evolution.
- `security.py`, `rate_limits.py`: session user, case authorisation, password hashing, CSRF and development rate limits.
- `extraction.py`: file parsers and candidate-field extractors.
- `document_service.py`: upload validation, private storage, checksums, provenance persistence and document cleanup.
- `retrieval.py`: per-case policy clause search.
- `rules.py`: human-review lead generation, deterministic claim calculation, settlement reconciliation and stale-draft invalidation.
- `ai_assist.py`: optional redaction and bounded text-generation helper.
- `main.py`: routes, view models, orchestration and API surface.

## Key data flow

1. The upload handler caps bytes before parsing. PDF signature and DOCX ZIP package are checked, and duplicate SHA-256 content is rejected within a case.
2. Parsing returns per-page text, extraction method and warnings. Native PDF extraction is preferred; OCR is attempted for sparse pages only.
3. Parsed output creates a Document row with checksum/page count/method plus candidate ExtractedFact, PolicyClause, BillLine or SettlementLine rows.
4. Policy clauses are indexed with a case identifier. Every search also filters by the active case ID.
5. Coverage analysis writes retrieval leads and RuleEvaluation rows. It never changes `review_status` to admissible/excluded.
6. The estimate refuses to run until all bill lines are reviewed and policy inputs are explicitly confirmed. It writes the line-by-line ledger and a versioned calculation profile.
7. Settlement reconciliation separately stores insurer-stated amounts/reasons and creates open discrepancies for amount variance or missing clause explanations.
8. Grievance drafts are versioned. A new upload, reanalysis, calculation, settlement reconciliation or relevant deletion marks old drafts stale.

## Retrieval evaluation

A five-query synthetic smoke set covers room rent, co-payment, non-medical exclusions, waiting period and pre/post-hospitalisation. The seeded documents return the expected conceptual clause at rank 1 for all five queries (Recall@5 = 1.0; MRR = 1.0). This is a narrow fixture regression, not an independent benchmark or a production accuracy claim. See `RETRIEVAL_EVALUATION.md`.

## Failure behaviour

- Parse errors are recorded as user-visible upload feedback; a failed parse is not treated as empty evidence.
- OCR absence yields a page warning and does not fabricate text.
- Retrieval errors roll back the failed search transaction and use the case-scoped lexical fallback.
- AI provider errors leave the non-AI claim workflow usable.
- Invalid model JSON or unrecognised citation IDs are rejected.
- Calculations fail closed when a bill line is unreviewed or policy inputs are not confirmed.

## Deployment shape

`Dockerfile` builds a non-root Python container. `docker-compose.yml` starts PostgreSQL 16 and the app, applies Alembic migrations and uses persistent local volumes for database/uploads. Compose is a development stack, not a public production hardening bundle. Public deployment still requires an operator-managed TLS ingress, managed encrypted storage, secrets, backups, retention controls, malware scanning, central monitoring and deployment-specific security review.
