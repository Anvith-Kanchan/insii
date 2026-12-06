# Backend — deterministic claim engine

## Setup (from `backend/`)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[test,api]'
```

## Tests
```bash
pytest -q
```

## Run the API
```bash
uvicorn app.main:app --reload --port 8000
```

- `GET /health`
- `POST /v1/claims/estimate`
- OpenAPI UI: `http://localhost:8000/docs`

The calculation profile is illustrative. Its input classifications must be reviewed and confirmed from the actual policy; it does not make coverage determinations.
