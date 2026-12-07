# Second-pass research and improvement matrix

This pass was performed after the first full workflow was in place. The goal is to find improvements with direct customer/reviewer impact, not to add technologies for novelty.

Scoring: impact (1–5), reliability/security gain (1–5), effort (1–5 where 5 is large). Candidates are engineering priorities, not measured product outcomes.

| # | Opportunity | Impact | Reliability / safety | Effort | Decision |
|---:|---|---:|---:|---:|---|
| 1 | Policyholder self-registration with role fixed to `policyholder` | 4 | 4 | 2 | **Implemented** |
| 2 | Secure source-file download with case ACL and no-store headers | 4 | 5 | 2 | **Implemented** |
| 3 | Safe source deletion, FTS cleanup, dangling clause reference cleanup and estimate invalidation | 4 | 5 | 3 | **Implemented** |
| 4 | Mark previous grievance drafts stale when evidence or calculations change | 5 | 4 | 2 | **Implemented** |
| 5 | PostgreSQL GIN index for repeated full-text policy retrieval | 3 | 3 | 2 | **Implemented** |
| 6 | Small repeatable retrieval evaluation set with Recall@5 and MRR | 4 | 4 | 2 | **Implemented** |
| 7 | OCR fallback test using an actual scanned PDF page | 4 | 4 | 3 | **Implemented** |
| 8 | RapidOCR comparative benchmark with table/bounding-box scoring | 3 | 3 | 4 | Deferred: requires representative document corpus and benchmark |
| 9 | Asynchronous document-processing jobs with retries and status polling | 4 | 4 | 4 | Deferred: a queue adds deployment complexity; current bounded demo processes synchronously |
| 10 | Malware scanning and parser sandbox/quarantine | 5 | 5 | 4 | Production blocker; not implemented |
| 11 | Managed encrypted object storage, DB encryption verification and key rotation | 5 | 5 | 4 | Production blocker; not implemented |
| 12 | Immutable audit events with tamper-evident export | 4 | 5 | 4 | Deferred; timeline events are not cryptographically immutable |
| 13 | Explicit policy version/endorsement precedence by effective date | 5 | 5 | 5 | Deferred; needed for accurate real claims |
| 14 | Redis-backed rate limiting and distributed abuse controls | 3 | 4 | 3 | Deferred; process-local limiter is documented |
| 15 | Regional-language OCR plus document-language detection | 3 | 3 | 4 | Deferred pending sample corpus and language-specific quality tests |
| 16 | Retention/deletion workflow and consent ledger for external data processing | 5 | 5 | 4 | Production blocker; privacy operations not complete |

## Implemented selections

The highest immediate value items selected for this iteration were #1 (real policyholder onboarding), #3 and #4 (correct lifecycle handling when source material changes), #5 (index PostgreSQL retrieval), and #6/#7 (retrieval/OCR regression evidence). Source download #2 was also kept as a must-have workflow capability.

These updates improve the complete demonstration path while retaining the key safety rule: the system must not convert uncertainty into a definitive claim decision.

## Research basis

- PostgreSQL documents GIN as its preferred full-text search index type for regularly searched text vectors: https://www.postgresql.org/docs/16/textsearch-indexes.html
- PyMuPDF documents the high cost of OCR compared with native extraction and recommends selective page OCR/caching: https://pymupdf.readthedocs.io/en/latest/ocr/index.html
- OWASP 2025 LLM risks include prompt injection, sensitive information disclosure, improper output handling and excessive agency: https://genai.owasp.org/llm-top-10/
- MeitY's DPDP Rules 2025 notification phases commencement; it is unsafe to assume every duty is operative from one date: https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf

## Not done / production blockers

The matrix intentionally retains high-risk unimplemented work. In particular, no real health documents should be processed until storage encryption, malware scanning, privacy notice/consent and retention/deletion controls, independent security review and legal assessment are complete.
