# Demo script (planned)

## Story

A family receives a hospital settlement letter that is lower than expected. They are not told merely that the insurer is wrong; they need to understand the exact reasons, which reasons are supported by their contract, and what additional evidence could clarify the rest.

## Flow

1. Open a seeded, explicitly synthetic case.
2. Inspect uploaded policy, hospital bill, discharge summary and settlement statement.
3. Show extracted table rows and page references. Correct one deliberately ambiguous extracted value.
4. Open a bill line and inspect matching policy clauses, limits and endorsements.
5. Run the estimate and expand the rupee-by-rupee ledger.
6. Import settlement and show reconciled line items.
7. Filter potential issues by evidence strength: supported, unresolved, or explained by the available contract.
8. Generate an editable grievance draft with each factual assertion linked to evidence.
9. Show the claim timeline and outstanding information checklist.

## Judge-facing proof

- Re-run a calculation after changing one confirmed input and show the exact ledger delta.
- Disable the AI provider and demonstrate that source review, clause lookup and deterministic calculations still work.
- Open each citation and navigate to the exact page.
- Show that uncertain claims are not written as definitive accusations.

All demo case data must be synthetic and marked as such. Never use real policyholder documents in public demo media.
