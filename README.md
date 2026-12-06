# Insii — Health Insurance Claim Intelligence

**Understand every deduction. Verify every decision. Know what to do next.**

Insii is an evidence-first health-insurance claim intelligence and resolution workspace designed for policyholders and claims reviewers in India.

> **Current status:** Initial repository scaffold and deterministic claim-estimate API slice. The complete document-to-resolution application is not yet implemented.

## The problem

A health-insurance claim is spread across policy schedules, endorsements, bills, discharge summaries, pre-authorisation records and insurer settlement letters. Policyholders often cannot connect a deduction to the exact clause or reproduce the insurer's arithmetic.

Insii is designed to create a traceable claim file that links each bill line and settlement deduction to source evidence, the relevant policy wording and version, deterministic calculation steps, missing information and uncertainty, reviewer decisions and an editable evidence-linked grievance draft.

Insii is a decision-support tool, not an insurer, TPA, medical provider or legal adviser. It must not label a deduction unlawful or fraudulent solely because it differs from an estimate.

## Product principles

1. **Evidence before language models.** Every material conclusion must point back to a source document, page and excerpt.
2. **Deterministic money.** Monetary calculations run in tested code with explicit formulas, rounding rules and a reproducible ledger.
3. **No invented policy terms.** Missing or ambiguous clauses are surfaced for human review.
4. **Separate fact, inference and uncertainty.** Extracted facts, model interpretations and unresolved questions are different data types.
5. **Privacy by design.** Health and identity documents require strong access control, encryption, retention controls and careful logging.
6. **Graceful degradation.** Claim arithmetic and source inspection should remain available when an AI provider is unavailable.

## Intended workflow

1. Create a claim case.
2. Upload policy, bill, discharge summary, pre-authorisation and insurer correspondence.
3. Parse native PDFs and scanned pages, preserving page coordinates and table structure.
4. Review extracted fields and correct them before analysis.
5. Map charges to policy provisions with citations.
6. Run a deterministic estimate with visible line-item arithmetic.
7. Import the insurer settlement and reconcile it against the estimate and original bill.
8. Classify each variance as explained, potentially contestable, unresolved or outside available evidence.
9. Assemble evidence and create an editable grievance draft.
10. Track claim milestones, submissions and responses.

## Current executable slice: deterministic claim estimate API

The `backend/` folder contains a Pydantic-validated input contract, deterministic Decimal-based estimate calculator, calculation ledger and FastAPI endpoints. It applies reviewed line classifications, an explicit aggregate cap/remaining sum-insured ceiling, deductible and co-pay in a documented illustrative order.

It does **not** yet parse policy documents, decide coverage, model every policy clause or reconcile settlement letters. The calculator explicitly warns that its calculation ordering is illustrative and must be confirmed against the actual contract.

### Run locally

From `backend/`:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[test,api]"
python -m pytest -q
uvicorn app.main:app --reload --port 8000
```

Try `GET /health` and `POST /v1/claims/estimate` in `http://localhost:8000/docs`. Use test data only; do not submit real health documents to this early scaffold.

## Proposed technical direction

- TypeScript web client for case review, evidence inspection and claim dashboards.
- Python API for document processing and domain calculations.
- PostgreSQL for case data and audit records; encrypted object storage for originals.
- Structured PDF extraction first, OCR/layout analysis for scans and difficult tables.
- Hybrid lexical + vector retrieval with metadata filtering for policy clauses.
- LLMs only for bounded extraction/classification/drafting tasks, always schema-validated and source-grounded.
- A deterministic settlement engine for all rupee arithmetic.

The frontend, authentication, persistence, document ingestion, OCR/RAG, settlement reconciliation and production deployment remain unimplemented. Technology choices will be verified and pinned as implementation proceeds.

## Documentation

- [Product specification](docs/PRODUCT_SPEC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Research notes](docs/RESEARCH.md)
- [Security and privacy plan](docs/SECURITY.md)
- [Logical data model](docs/DATA_MODEL.md)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Backend setup](backend/README.md)

## Research references

- IRDAI, *Protection of Policyholders' Interests, Operations and Allied Matters of Insurers Regulations, 2024*.
- IRDAI, *Master Circular on Health Insurance Business*, 29 May 2024.
- IRDAI Bima Bharosa portal and grievance FAQs: https://bimabharosa.irdai.gov.in/
- Ministry of Finance / Press Information Bureau, health insurance sector and claims/grievance figures, 26 March 2026: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2245575

Regulatory applicability and timelines depend on the relevant instrument, policy, claim type and facts. Insii must show the source and effective date and must not generalise a rule beyond its scope.

## License

MIT. See [LICENSE](LICENSE).
