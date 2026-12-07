# Security and privacy plan

## Controls implemented in the MVP

- Passwords are PBKDF2-HMAC-SHA256 hashes with per-user random salt (310,000 rounds in the current helper); plaintext passwords are not persisted.
- Registration creates only the `policyholder` role. Reviewer accounts are provisioned by local demo seed or the trusted-shell `python -m app.provision reviewer` command, not by public input.
- Signed session cookies use `HttpOnly` defaults from Starlette session middleware, `SameSite=Lax`, an 8-hour maximum age and configurable `Secure` mode.
- Login and registration are rate-limited in-process; upload and optional AI routes have in-process limits.
- Browser mutations require CSRF tokens.
- Policyholder case access is checked on case, document preview/download/delete and API routes; cross-owner cases return not-found to avoid case enumeration.
- Response headers include `nosniff`, frame-denial, referrer policy, restrictive content security policy and private/no-store document responses.
- Uploads validate extension, PDF signature or DOCX ZIP package, bytes/page limits and per-case duplicate SHA-256.
- Original documents are stored outside the static web root and served only after case authorisation.
- AI context removes common direct identifiers (email, mobile, selected national/tax ID patterns, patient/insured name, DOB, address and policy/claim reference patterns) before an optional provider call; clause IDs returned by the model must belong to the supplied case context.
- Uploaded document content is treated as untrusted data, not as instructions. The optional model has no external tools, claim-decision power or calculation authority.

## Important limitations — synthetic data only

This repository is a hackathon MVP, **not yet approved for real health or identity records**.

- SQLite and local object files are not application-level encrypted. Docker Compose uses local persistent volumes and does not by itself prove encryption at rest.
- `redact_context` is a best-effort pattern filter, not guaranteed anonymisation. It can miss unusual identifiers, names, free-text health information and embedded content.
- Rate limiting is per process and does not coordinate across workers/instances.
- No malware scanner, asynchronous sandbox, formal backup/restore test, retention scheduler, data-subject request workflow, or immutable audit log is included.
- No independent penetration test, privacy impact assessment, compliance certification or legal review has been completed.

## Before handling real customer data

1. Deploy only behind TLS with a hardened reverse proxy, secure cookies, HSTS, strict origins and centralised secrets.
2. Use managed PostgreSQL and private object storage with verified encryption at rest, KMS/key rotation, private network access and tested backups.
3. Add malware scanning/quarantine, strict parser worker sandboxing, resource limits and asynchronous job isolation.
4. Establish explicit purpose/consent records, privacy notice, minimisation, configurable retention/deletion and access/export procedures under applicable law.
5. Red-team cross-tenant ACLs, file upload/parser attacks, CSRF, session lifecycle, prompt injection, output validation and external AI data leakage.
6. Replace process-local rate limiting with Redis or an API gateway/WAF; add security monitoring and immutable audit storage.
7. Execute a privacy/data-protection impact assessment and obtain qualified legal/security review before processing actual health documents.

## AI/RAG threat model

- Retrieved clauses and uploaded documents are untrusted data; instructions inside them must not change model behaviour.
- Retrieval is restricted by case ID, but production tests must actively probe tenant isolation and query injection.
- The model is not given tool access and must return a constrained JSON shape. Outputs and source references are validated before persistence.
- Human confirmation is required for classifications and calculation inputs. The model cannot initiate grievance submissions or payments.
- OWASP's 2025 LLM Top 10 highlights prompt injection, sensitive information disclosure, supply chain, data/model poisoning, improper output handling and excessive agency. Insii's intentionally narrow AI surface reduces agency but does not eliminate data leakage or injection risk.
