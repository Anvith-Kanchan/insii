# Research notes

Research snapshot: 7 December 2026. Re-verify official instruments, effective dates and insurer policy wording before any production or legal use.

## Problem evidence

The Ministry of Finance / Press Information Bureau release dated 26 March 2026 reports for FY 2024–25:
- health insurance premiums exceeded ₹1.2 lakh crore;
- 87.50% claim-paid ratio by number of claims (compared with 82.46% in FY 2023–24);
- 1,37,361 general and health insurance grievances were reported on Bima Bharosa, and 1,27,755 (93%) were disposed of during the year;
- deduction/disallowance reasons include co-payment, sub-limits, top-up deductibles, room-rent caps, proportionate charges and non-medical expenses.

Source: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2245575

These figures establish process scale, not the probability that any particular claim deduction is wrong.

## Grievance pathway reference

IRDAI's Bima Bharosa portal provides an official grievance route and FAQ. The FAQ describes first raising the issue with the insurer's Grievance Redressal Officer, supplying a written complaint and supporting evidence, retaining acknowledgement, and escalation if unresolved. It states a 15-day insurer grievance resolution expectation. Verify the latest official guidance and exact applicability before presenting a deadline to a user.

- Portal: https://bimabharosa.irdai.gov.in/
- FAQ: https://bimabharosa.irdai.gov.in/Home/FAQ
- IRDAI policyholder protection regulations: https://financialservices.gov.in/sites/default/files/Act-Policies/2026-01/IRDAI--Protection-of--Policyholder-s-Interests--operations-and-allied-matters-of-insurers--Regulations--2024-01.pdf

The 2024 IRDAI Master Circular on Health Insurance Business is referred to by circular number IRDAI/HLT/CIR/PRO/84/5/2024 dated 29 May 2024 in official IRDAI materials. This project does not translate every requirement into executable rules.

## Privacy / data protection context

MeitY lists the Digital Personal Data Protection Rules, 2025 and a separate enforcement timeline as published on 14 November 2025. The Gazette notification (G.S.R. 846(E), dated 13 November 2025) phases commencement: Rules 1, 2 and 17–21 on publication; Rule 4 one year later; Rules 3, 5–16, 22 and 23 eighteen months later. Do not describe every rule as already operative on the same date. The applicable Act provisions and subsequent corrigenda/notifications must also be checked.

- MeitY document listing: https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa
- Gazette notification: https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf

## Document extraction choices

- PyMuPDF supports page-level OCR through `get_textpage_ocr`; its documentation states that OCR can be roughly 1,000 times slower than standard text extraction, so the application attempts native extraction first and applies OCR only to sparse pages. Cache OCR results in future worker deployment rather than reprocessing pages.
- PyMuPDF documentation currently recommends RapidOCR in its built-in adaptor docs; this is a candidate to benchmark, not a dependency selected in this MVP. The documentation's 370-document figures are project-reported and should not be treated as an independent Insii benchmark.
- This MVP uses PyMuPDF + Tesseract fallback because Tesseract is straightforward to package and the test suite can exercise an actual scanned page. OCR output remains a candidate for human verification.

Sources:
- https://pymupdf.readthedocs.io/en/latest/ocr/index.html
- https://pymupdf.readthedocs.io/en/latest/page.html
- https://github.com/pymupdf/PyMuPDF/blob/main/docs/ocr/index.rst

## Retrieval choices

- SQLite FTS5/BM25 gives a reproducible zero-service retrieval baseline for the synthetic demo.
- PostgreSQL `tsvector` and `ts_rank_cd` avoid an extra vector database for policy wording. PostgreSQL's official docs identify GIN as the preferred full-text search index for frequently searched vectors.
- Semantic vectors and reranking were not added without a representative labelled insurance-document corpus. Keyword + phrase retrieval is more inspectable for an initial prototype and can be evaluated before introducing model-dependent ranking.

Source: https://www.postgresql.org/docs/16/textsearch-indexes.html

## AI safety research

OWASP's 2025 Top 10 for LLM applications includes prompt injection, sensitive information disclosure, supply-chain vulnerabilities, data/model poisoning, improper output handling and excessive agency. Insii therefore treats uploaded policy content as untrusted, restricts model context to a single case, requires consent before any external request, validates output shape/citations and gives the model no tool or calculation authority. The current redaction filter is best effort and not a guarantee of anonymisation.

Source: https://genai.owasp.org/llm-top-10/

## Competitive framing / alternatives

- Insurer/TPA portals are the authoritative claim submission/status channel but each is tied to a provider.
- Bima Bharosa is the official grievance channel; Insii should prepare evidence and editable text, not replace or impersonate it.
- Broker/advisory platforms assist with policy purchase/comparison; Insii's wedge is claim-level traceability from a specific bill line to the actual contract clause and insurer settlement line.

This is product positioning, not a completed competitor feature audit. Customer interviews and real insurer workflow validation remain outstanding.

## Research limitations

No insurer partnership, customer interviews, real policyholder corpus, independent parser benchmark, formal legal opinion or external penetration test has been completed. All demonstration content is synthetic.
