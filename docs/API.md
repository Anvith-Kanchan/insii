# API overview

The interactive OpenAPI page is served at `/api/docs`; the JSON schema is `/api/openapi.json`.

## Health

- `GET /health` — process-level liveness.
- `GET /ready` — database readiness check.

## Authenticated case endpoints

- `GET /api/cases` — cases available to the current user.
- `GET /api/cases/{case_id}` — case, documents, bill lines and calculated values.
- `GET /api/cases/{case_id}/clauses?q=...` — case-scoped clause retrieval.
- `POST /api/cases/{case_id}/analyze` — create retrieval leads for bill-line review.
- `POST /api/cases/{case_id}/estimate` — calculate after explicit review and policy confirmation.

Browser routes for document upload/preview/download/delete, policy settings, settlement reconciliation, grievance generation/editing and reviewer notes are implemented in `app/main.py`. Mutating browser routes require a form CSRF token. Mutating JSON endpoints require the `x-csrf-token` header from the authenticated session.

All routes except `/login`, `/register`, `/health` and static assets require a valid session. Case access is enforced by owner ID, except reviewer/admin roles.
