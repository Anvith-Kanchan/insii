# Insii — Health Insurance Claim Intelligence

**Understand every deduction. Verify every decision. Know what to do next.**

Insii is an evidence-first health-insurance claim intelligence and resolution workspace designed for policyholders and claims reviewers in India.

> **Current status:** Initial repository scaffold and product specification. The application workflows, document processing and claim calculations are not yet implemented. This README deliberately does not claim otherwise.

## The problem

A health-insurance claim is spread across policy schedules, endorsements, bills, discharge summaries, pre-authorisation records and insurer settlement letters. Policyholders often cannot connect a deduction to the exact clause or reproduce the insurer's arithmetic.

Insii is designed to create a traceable claim file that links each bill line and settlement deduction to:
- extracted source evidence and page references;
- the relevant policy wording and version;
- deterministic calculation steps;
- missing information and uncertainty;
- a reviewer decision and its rationale;
- an editable, evidence-linked grievance draft.

Insii is a decision-support tool, not an insurer, TPA, medical provider or legal adviser. It must not label a deduction unlawful or fraudulent solely because it differs from an estimate.

## Product principles

1. **Evidence before language models.** Every material conclusion must point back to a source document, page and excerpt.
2. **Deterministic money.** Monetary calculations run in tested code with explicit formulas, rounding rules and a reproducible ledger.
3. **No invented policy terms.** Missing or ambiguous clauses are surfaced for human review.
4. **Separate fact, inference and uncertainty.** Extracted facts, model interpretations and unresolved questions are different data types.
5. **Privacy by design.** Health and identity documents require strong access control, encryption, retention controls and careful logging.
6. **Graceful degradation.** Extraction and claim review remain inspectable when an AI provider is unavailable.

## Intended end-to-end workflow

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

## Proposed technical direction

The final stack will be selected and tested against repository and deployment constraints. The current product hypothesis is:
- TypeScript web application for case review, evidence inspection and claim dashboards.
- Python API for document processing and domain calculations.
- PostgreSQL for case data and audit records; object storage for encrypted originals.
- Structured PDF extraction first, OCR/layout analysis for scans and difficult tables.
- Hybrid lexical + vector retrieval with metadata filtering for policy clauses.
- LLMs only for bounded extraction/classification/drafting tasks, always schema-validated and source-grounded.
- A deterministic settlement engine for all rupee arithmetic.

No model, extraction accuracy, deployment or integration is claimed complete at this stage.

## Repository structure

```
.
├── README.md
├── .gitignore
├── .env.example
├── LICENSE
├── docs/
│   ├── PRODUCT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── RESEARCH.md
│   ├── SECURITY.md
│   ├── DATA_MODEL.md
│   └── DEMO_SCRIPT.md
└── .github/
    └── workflows/
        └── ci.yml
```

## Development

The implementation scaffold is being established. Setup and run commands will be added once the application framework and dependencies are committed. Do not copy credentials into tracked files.

## Research references

- IRDAI, *Protection of Policyholders' Interests, Operations and Allied Matters of Insurers Regulations, 2024*.
- IRDAI, *Master Circular on Health Insurance Business*, 29 May 2024.
- IRDAI Bima Bharosa portal and grievance FAQs: https://bimabharosa.irdai.gov.in/
- Ministry of Finance / Press Information Bureau, health insurance sector and claims/grievance figures, 26 March 2026: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2245575

Regulatory applicability and timelines depend on the relevant instrument, policy, claim type and facts. Insii must show the source and effective date and must not generalise a rule beyond its scope.

## License

MIT. See [LICENSE](LICENSE).
