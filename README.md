# Insii — Health Insurance Claim Intelligence

Evidence-backed health-insurance claim review for policyholders and claims reviewers in India.

**Status:** Working hackathon MVP; not production-ready for real patient or policyholder data.

## Capabilities

- Policyholder registration, login, case-scoped access and reviewer queue.
- PDF, DOCX and TXT upload with file validation, SHA-256 deduplication and private storage.
- Native PDF text extraction, page citations, table extraction and sparse OCR fallback.
- Case-scoped policy clause search (SQLite FTS5/BM25; PostgreSQL full-text search with GIN index).
- Extracted facts and bill-line suggestions require human review.
- Versioned deterministic Decimal claim calculations with visible rupee ledger.
- Settlement comparison, deduction explanations and evidence-linked grievance drafts.
- Editable grievance revisions, stale-draft detection, timeline and reviewer notes.
- Optional external AI evidence-summary assistance with consent, schema checks and best-effort PII redaction. AI never sets coverage or calculates money.
- Synthetic sample claim, migration scripts, Docker Compose for PostgreSQL, CI and 21 automated tests.

## Run locally

Requires Python 3.11+ and (for scanned-PDF OCR) Tesseract with English language data.

```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. Demo credentials are listed in the development README and must never be reused in public deployments.

For PostgreSQL, from repository root: copy `.env.example` to `.env`, set strong secrets and a database URL, then run `docker compose up --build`. Docker must be installed.

## Documentation

- `docs/PRODUCT_SPEC.md`: scope and acceptance criteria.
- `docs/ARCHITECTURE.md`: service boundaries and flows.
- `docs/DATA_MODEL.md`: persistence and provenance contract.
- `docs/SECURITY.md`: threat model and production controls.
- `docs/RESEARCH.md`: dated evidence and external references.
- `docs/OPPORTUNITY_MATRIX.md`: second research pass and selected improvements.
- `docs/RETRIEVAL_EVALUATION.md`: small synthetic retrieval regression set.
- `docs/API.md`: HTTP endpoints.
- `docs/DEMO_SCRIPT.md`: reproducible judge walkthrough.

## Important limitations

All example claims are synthetic. OCR/table parsing is best-effort and must be reviewed. The rules engine implements an explicitly named illustrative calculation profile; it does not encode every policy mechanic or give legal coverage determinations. Retrieval smoke-test scores are from a tiny synthetic corpus, not representative accuracy. External AI is optional and disabled unless configured.

Do not upload real health/identity documents to this hackathon MVP. Before production, add malware scanning, managed encryption/key rotation, production object storage, shared/distributed rate limiting, tested deletion/retention workflows, stronger observability, threat modelling and security review, user consent and data-processing agreements, and insurer/claims expert validation. No public deployment is included because no hosting credentials or domain were supplied.

## Research and regulatory context

See `docs/RESEARCH.md`. Regulatory references are dated source material, not universal rules; always verify the applicable policy wording, endorsements and current official guidance.

## License

MIT.
