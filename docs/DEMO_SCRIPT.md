# Demo script and judge Q&A

## Seven-minute demonstration

### 0:00–0:40 — The problem

A family has a hospital bill, policy wording and settlement letter. They see a lower payout but cannot easily connect each deduction to the contract.

### 0:40–1:30 — Open the synthetic case

Sign in with the local demo policyholder account and open `INS-2026-0418`. Explain that every person, insurer, hospital and document in this case is fabricated for the demo.

### 1:30–2:25 — Document evidence

Open the policy, bill, discharge summary, pre-authorisation and settlement uploads. Show extracted facts, page number and source excerpt. Point out that an extraction confidence is not a coverage confidence and that a reviewer can mark facts checked.

### 2:25–3:20 — Policy intelligence

Open coverage review. Run analysis and show the retrieved room-rent, exclusion and co-payment passages. Search one policy phrase. Explain that retrieved provisions are leads, not automatic decisions.

### 3:20–4:10 — Deterministic estimate

Show the bill-line human classifications and confirmed settings. Run the estimate. Expand the ledger and trace gross bill amount, excluded lines, room-rent cap, aggregate cap if configured, remaining sum insured, deductible and co-payment. Re-run after changing a reviewed input to show invalidation/recalculation.

### 4:10–5:10 — Settlement verification

Open settlement lines and show actual amount, estimated amount, difference and each deduction explanation. Highlight an item without a sufficiently specific retrieved clause as an evidence question, not as a finding of illegality.

### 5:10–6:10 — Resolution

Generate a grievance draft, edit a sentence and save a new version. Show that a material evidence change marks the old draft stale.

### 6:10–7:00 — Reviewer and resilience

Open the reviewer queue with the reviewer demo account. Show case history and reviewer note. Explain that AI is optional; all calculations, page links and clause retrieval operate without an AI provider.

## Demo accounts (local development only)

- Policyholder: `policyholder@insii.demo` / `InsiiDemo2026!`
- Reviewer: `reviewer@insii.demo` / `InsiiReview2026!`

Do not deploy these credentials. On a production deployment, set `SEED_DEMO=false` and provision named reviewer users out-of-band.

## Judge Q&A

**Is Insii claiming the insurer is wrong?** No. It compares the insurer's statement with reviewed facts and the supplied policy text. A variance or missing clause is flagged for investigation, not treated as proof of wrongdoing.

**Why not let an LLM calculate the claim?** Financial arithmetic must be reproducible. A deterministic engine creates a line-by-line ledger; models are limited to optional, bounded text assistance.

**What happens with poor scans?** Sparse pages attempt OCR when Tesseract is installed. OCR failures are surfaced as warnings. Human source-page verification remains necessary.

**Can it support a real insurer policy?** It is a functional MVP and document workflow, but its rule profile does not implement every policy-specific condition or endorsement precedence. Real policy use requires dedicated rule modelling and legal/claims expert validation.

**Is it production-ready for health data?** No. It is a synthetic hackathon environment. Managed encryption, malware scanning, retention/consent operations, distributed rate limiting and independent security review are still required.
