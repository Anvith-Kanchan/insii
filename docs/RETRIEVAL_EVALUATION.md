# Policy retrieval evaluation

## Purpose

A small regression set checks whether the seeded synthetic policy retrieves the intended clause when a policyholder asks five representative questions. It guards against obvious indexing/query regressions; it does not establish real-world recall or legal correctness.

## Query set and expected concept

| Query | Expected clause concept |
|---|---|
| `room rent limit` | Room rent and boarding limit |
| `co payment percentage admissible claim` | Co-payment |
| `personal comfort toiletries excluded non payable list` | Non-medical exclusions |
| `pre existing disease waiting period portability diagnosis` | Waiting periods |
| `pre hospitalisation post hospitalisation days` | Pre and post hospitalisation |

## Method

- Search only within the seeded demo case.
- Ask for the top five results.
- A result is considered relevant when its stored title/body contains the expected concept phrase.
- Rank is the first returned matching clause.
- Metrics: Recall@5 (at least one relevant clause in top five) and mean reciprocal rank (MRR).

## Current result

| Metric | Result |
|---|---:|
| Queries | 5 |
| Recall@5 | 1.00 |
| MRR | 1.00 |
| Expected clause at rank 1 | 5 / 5 |

This is a deliberately tiny synthetic corpus with highly related query terms. It must not be advertised as 100% retrieval accuracy. The next evaluation should include several policy wording providers, schedules, endorsements, scanned/low-quality pages, paraphrased natural-language questions and adjudicated relevance labels from independent reviewers.

## Future evaluation plan

- Build a de-identified, permissioned corpus and a human-labelled gold set.
- Include paraphrases, misspellings, acronym expansions, exclusions, waiting periods, limits and endorsement precedence.
- Report Recall@k, MRR/nDCG, exact source-page accuracy and unsupported-answer rate.
- Test case/tenant isolation with adversarial cross-case canary clauses.
- Compare FTS5, PostgreSQL `tsvector`, hybrid BM25 + vectors and reranking before selecting a more complex retrieval stack.
