# Insii — Health Insurance Claim Intelligence

**Understand every deduction. Verify every decision. Know what to do next.**

Insii is an evidence-first health-insurance claim workspace for policyholders and claim reviewers. It connects hospital bills, policy wording, extracted facts, calculation steps and insurer settlement decisions into one traceable case file.

> **Project status:** Working hackathon MVP with an end-to-end synthetic demonstration, server-rendered application, FastAPI endpoints, PDF/DOCX/TXT intake, OCR fallback, case-scoped policy retrieval, deterministic calculations, settlement reconciliation, grievance drafts, reviewer queue, database migrations, Docker setup and automated tests. It is not a production insurance adjudication system and has not been approved for real patient data.

## Why Insii exists

A reimbursement claim is distributed across policy schedules, endorsements, itemised hospital bills, discharge summaries, pre-authorisation communications and settlement statements. Policyholders often cannot trace a deduction to the actual contract or reproduce the insurer's arithmetic.

Insii builds an evidence chain:

**Document → extracted fact / bill line → policy clause → human review → calculation ledger → settlement variance → grievance evidence.**

It does not assume that an amount different from an estimate is wrong, unlawful or fraudulent. It labels missing or ambiguous evidence and prepares questions for human review.

## Working application

### Policyholder workspace
- Create a claim case and upload policy, bill, discharge summary, pre-authorisation, claim form and insurer correspondence.
- Accept PDF, DOCX and UTF-8 text, with file signature/format validation, file-size/page limits, SHA-256 duplicate detection and page provenance.
- Extract candidate policy facts, policy clauses, itemised bill lines and settlement amounts.
- Inspect source-page references and explicitly mark extracted facts as checked.
- Search policy wording using SQLite FTS5 BM25 or PostgreSQL full-text search, with a case-scoped lexical fallback.
- Review each bill-line suggestion; retrieval never silently confirms admissibility.
- Confirm policy calculation settings, including sum insured, remaining balance, deductible, co-payment, room-rent cap, hospital days and optional aggregate limit.
- Run reproducible `Decimal` calculations with a line-by-line rupee ledger and visible assumptions.
- Upload and reconcile the insurer's settlement; identify amount variances and deductions lacking a sufficiently specific supporting clause.
- Generate, edit, version, download and regenerate a grievance draft. A source change marks the prior draft stale.
- Track documents, claim status and activity history.

### Claims reviewer workspace
- Reviewer role can inspect the shared review queue.
- Review bill lines, run policy retrieval and record reviewer notes.
- Decisions remain attributable to a user and timestamp.

### Optional AI assistance
An OpenAI-compatible chat-completions endpoint can create a de-identified evidence summary, only after explicit external-processing consent. The output is schema-checked and its clause IDs are validated against the supplied case sources. It cannot set coverage classifications, calculate money or submit grievances. AI is optional; the main workflow remains available without it.

## Architecture

```mermaid
flowchart TB
  U[Policyholder / reviewer] --> WEB[FastAPI + Jinja claim workspace]
  WEB --> AUTH[Session auth / CSRF / case ACL]
  WEB --> API[JSON API]
  WEB --> DOC[Upload & document service]
  DOC --> PARSE[PyMuPDF / DOCX / TXT / OCR fallback]
  PARSE --> FACT[Extracted facts + bill lines + policy clauses]
  FACT --> DB[(SQLite or PostgreSQL)]
  FACT --> IDX[FTS5 / PostgreSQL tsvector / lexical fallback]
  IDX --> REVIEW[Human-reviewed coverage suggestions]
  REVIEW --> RULES[Decimal rules & calculation ledger]
  RULES --> RECON[Settlement reconciliation]
  RECON --> GRIEV[Evidence-linked grievance drafts]
  DB --> REVIEW
  DB --> RECON
  DB --> GRIEV
```

See [architecture](docs/ARCHITECTURE.md), [data model](docs/DATA_MODEL.md) and [security plan](docs/SECURITY.md).

## Run locally

Requires Python 3.11+; Tesseract with the English language pack enables OCR for scanned PDFs.

```bash
cd backend
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1
python -m pip install -e '.[test,quality]'
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000`. The development environment uses SQLite and seeds a fully synthetic sample claim.

**Demo accounts (development only):**

| Role | Email | Password |
|---|---|---|
| Policyholder | `policyholder@insii.demo` | `InsiiDemo2026!` |
| Claims reviewer | `reviewer@insii.demo` | `InsiiReview2026!` |

Do not use these accounts or the default secrets on a public deployment. Use the environment variables in `.env.example` and rotate both demo passwords.

## Docker Compose / PostgreSQL

At the repository root:

```bash
cp .env.example .env
# Set APP_SECRET_KEY and POSTGRES_PASSWORD before use.
docker compose up --build
```

The compose stack starts PostgreSQL 16 and the app, applies Alembic migrations and exposes `http://localhost:8000`. It supports PostgreSQL `tsvector` retrieval and a GIN expression index. Compose is a development convenience; it sets `APP_ENV=development`, seeds synthetic demo users and does not configure a public TLS ingress.

For production, use `APP_ENV=production`, a high-entropy secret of at least 32 characters, `SEED_DEMO=false`, `SESSION_HTTPS_ONLY=true`, managed encrypted PostgreSQL/object storage, private networking, a reverse proxy with TLS, centralised secrets, backups and monitored retention/deletion policies. The application refuses startup in production with weak session settings or demo seeding enabled.

## Tests and quality checks

Run from `backend/`:

```bash
pytest --cov=app --cov-report=term-missing
ruff check app tests
bandit -q -r app -x tests
pip-audit
```

Current local suite: **21 tests passing** including full workflow, account registration, access-control, CSRF, document validation, source download, safe deletion, extraction, scanned-PDF OCR, retrieval regression, AI redaction and calculation invalidation. The GitHub Actions workflow runs the test and compile checks on supported Python versions. CI status: see [Actions](https://github.com/Anvith-Kanchan/insii/actions).

## Operator-only reviewer provisioning

To add a reviewer in a controlled server shell (from `backend/`):

```bash
python -m app.provision reviewer --email reviewer@your-org.example --name "Claims Reviewer"
```

The command prompts for a password twice and refuses to promote an existing policyholder account. Public registration can create policyholder accounts only.

## API endpoints

- `GET /health` and `GET /ready`
- `GET /api/openapi.json` and `GET /api/docs`
- `GET /api/cases` and `GET /api/cases/{case_id}`
- `GET /api/cases/{case_id}/clauses?q=room%20rent`
- `POST /api/cases/{case_id}/analyze`
- `POST /api/cases/{case_id}/estimate`

Browser endpoints cover login/logout, case creation, uploads, fact confirmation, bill-line review, policy settings, settlement import/reconciliation, grievance generation/edit/download and reviewer notes. Write endpoints require CSRF tokens.

## Important limitations

- All included claim and policy documents are synthetic. **Do not upload real patient or policyholder data to this hackathon build.**
- OCR and table extraction are best effort. Human verification is required; extraction confidence is not a legal or coverage confidence score.
- The current room-rent calculation caps the room line only. It deliberately does not infer proportionate deductions, ICU-linked rules, package logic, restoration benefits, floater sharing, disease-specific caps or other insurer-specific mechanics.
- The core calculator is versioned by code profile; full policy-specific rule authoring and amendment precedence are future work.
- SQLite and PostgreSQL are supported. SQLite is for development/demo; PostgreSQL is the Docker path. No multi-region scaling or queue-backed asynchronous parsing has been implemented.
- Rate limiting is process-local. Use Redis or a gateway/WAF for multi-worker production deployments.
- Optional external AI is disabled until configured. No real-world model evaluation or clinical/insurance adjudication validation is claimed.
- No public deployment was made because no hosting credentials/domain were supplied.

## Research and product evidence

- [Research notes and source links](docs/RESEARCH.md)
- [Retrieval evaluation set](docs/RETRIEVAL_EVALUATION.md)
- [Second-pass improvement opportunity matrix](docs/OPPORTUNITY_MATRIX.md)
- [Security and privacy](docs/SECURITY.md)
- [Demo script and judge Q&A](docs/DEMO_SCRIPT.md)

Regulatory materials are source references, not encoded universal claim rules. Always check the applicable policy version, endorsements and official guidance before acting.

## License

MIT. See [LICENSE](LICENSE).
