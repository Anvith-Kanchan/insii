# Insii backend

FastAPI application, claim domain services, migrations, static assets and server-rendered application pages.

## Local setup

Requires Python 3.11+ and (for OCR) Tesseract with the `eng` language pack.

```bash
cd backend
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[test,quality]'
uvicorn app.main:app --reload --port 8000
```

The development default uses SQLite and seeds one synthetic claim plus policyholder and reviewer demonstration users. It is intended for local demonstration only. See the root README for credentials, environment settings and Docker/PostgreSQL instructions.

## API

- `GET /health` — process health
- `GET /ready` — database readiness
- `GET /api/openapi.json` — OpenAPI schema
- `GET /api/docs` — Swagger UI
- `GET /api/cases` — authenticated cases visible to the current user
- `GET /api/cases/{case_id}` — case summary and ledger
- `GET /api/cases/{case_id}/clauses?q=...` — case-scoped policy retrieval
- `POST /api/cases/{case_id}/analyze` — retrieval suggestions (CSRF required)
- `POST /api/cases/{case_id}/estimate` — deterministic calculation (CSRF required)

The browser workspace uses additional form endpoints for uploads, human review, settlement verification and grievance drafts. All writes require session authentication and CSRF validation.

## Tests

From `backend/`:

```bash
pytest --cov=app --cov-report=term-missing
ruff check app tests
bandit -q -r app -x tests
pip-audit
```

The tests seed synthetic data in a temporary SQLite database. They do not contact an external AI service or an insurer.

## Calculation boundary

`app/rules.py` is the product calculation profile. The earlier generic calculator is retained as a transparent reusable primitive in the module history, but the current claim estimate uses the case model and `Decimal` arithmetic. All bill classifications and policy inputs must be human-confirmed. Unsupported policy mechanics must stay unresolved instead of being inferred.
