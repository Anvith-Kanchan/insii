# Research notes

Research snapshot: 6 December 2026. Recheck primary sources before using any rule in production.

## Problem evidence

The Ministry of Finance / Press Information Bureau release dated 26 March 2026 reports:
- health insurance premiums exceeded ₹1.2 lakh crore in FY 2024–25;
- claim-paid ratio by number of claims: 85.66% (FY 2022–23), 82.46% (FY 2023–24), 87.50% (FY 2024–25);
- 1,37,361 general and health insurance grievances were reported on Bima Bharosa in FY 2024–25, of which 1,27,755 (93%) were disposed of during that year;
- examples of disallowance reasons include sum insured exhaustion, co-payment, sub-limits, top-up deductibles, room-rent caps, proportionate charges and non-medical expenses.

Source: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2245575

## Regulatory workflow reference

The IRDAI 2024 policyholder protection regulations include provisions on settlement of claims and grievance redressal. The relevant instrument and policy version must be read before encoding a claim rule.

Official Gazette PDF: https://financialservices.gov.in/sites/default/files/Act-Policies/2026-01/IRDAI--Protection-of--Policyholder-s-Interests--operations-and-allied-matters-of-insurers--Regulations--2024-01.pdf

IRDAI Bima Bharosa FAQ states that a policyholder should first approach the insurer's Grievance Redressal Officer, submit a written complaint with supporting documents and obtain acknowledgement. It states the insurer should resolve the complaint within 15 days and provides escalation directions.

Portal: https://bimabharosa.irdai.gov.in/Home/FAQ

Never hard-code these into a universal deadline engine without checking applicable circular, claim context, current portal guidance and any superseding update.

## Document technology to evaluate

- OpenDataLoader PDF: https://github.com/opendataloader-project/opendataloader-pdf
  Its project page reports comparative extraction metrics; treat those as vendor/project-reported benchmark results and reproduce on our own claim-document corpus before selecting.
- PaddleOCR: https://github.com/PaddlePaddle/PaddleOCR
  Candidate OCR/layout stack for scanned pages; test table fidelity, language support, latency and runtime size on representative policy and bill samples.
- Docling: https://github.com/docling-project/docling
  Candidate structural PDF parser; evaluate table, reading order and deployment trade-offs.

## Competitor / alternative landscape

- Insurer and TPA claim portals: authoritative for submission/status but generally controlled by each insurer and not a cross-document independent explanation layer.
- IRDAI Bima Bharosa: official grievance route and complaint tracking; Insii should prepare and organise evidence, not impersonate or replace this channel.
- Insurance advisory and comparison services (for example Ditto): valuable for purchase guidance and insurer comparisons, but the product wedge here is claim-level policy-to-bill-to-settlement traceability. This is an initial positioning hypothesis, not a comprehensive competitor audit.

## Research limitations

No customer interviews, insurer partnership, production claims corpus or verified competitor feature matrix has yet been completed. Do not claim customer validation or benchmark performance. Synthetic cases must be labelled synthetic.
