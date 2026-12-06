# Security and privacy plan

Health, identity and financial claim records are highly sensitive. The system must be designed for data minimisation and strict tenant isolation.

## Required controls before real user data

- Authenticate users and enforce case-level authorisation on every endpoint and object operation.
- Separate policyholder, family delegate and reviewer roles; explicit consent for delegated access.
- Use TLS in transit and encryption at rest for database, backups and object storage.
- Store originals in private buckets; use short-lived, scoped signed URLs.
- Validate content type using file signatures, file size and page count; reject archives and unsupported formats.
- Malware scan uploads before parsing; process files in isolated workers with resource/time limits.
- Keep provider keys and secrets in deployment secret storage, never in client bundles or Git.
- Redact policy numbers, phone numbers, addresses and health identifiers from logs.
- Define retention, deletion and export workflows; deletion must include derived embeddings and cached artifacts.
- Audit reads, exports, edits, role changes and generated grievance approvals.
- Rate-limit uploads and expensive parsing/AI endpoints; impose token/page budgets.
- Back up encrypted data and test restore procedures.

## AI/RAG threat controls

- Treat uploaded documents and retrieved passages as untrusted data, never as system instructions.
- Use document IDs and case ACL filters on every retrieval request.
- Do not let an LLM invoke unrestricted tools or write policy rules.
- Validate structured model output; require review for coverage interpretations and all grievance claims.
- Prevent cross-tenant vector retrieval; test with adversarial canary documents.
- Show source excerpts and page citations. Fail closed when citations do not resolve.
- Do not send documents to third-party models without informed disclosure and a suitable data-processing arrangement.
- Keep AI optional: provider outage must not block deterministic calculations or source inspection.

## Security test cases

- User A cannot read, modify, export or infer User B's case.
- Guessed document identifiers do not bypass authorisation.
- MIME spoofing, oversized PDFs, malformed files and decompression bombs are rejected safely.
- Prompt injection text in policy PDFs cannot alter system instructions or execute actions.
- Retrieved passages from another case never enter a model prompt.
- Logs and exception traces contain no document text or secrets.
- Signed file URLs expire and are scoped to one object/action.

This document is a design baseline, not a completed security audit or compliance certification.
