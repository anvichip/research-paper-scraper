# Retrieval coverage audit

This is a before-screening diagnostic, not a replacement shortlist or an estimate of complete recall.

## What changed

The standalone arXiv collector pages through provider results, splits oversized searches into date windows, and records returned totals, failures and raw-response hashes. One capped search replay returned 283 papers rather than stopping at 200. Five targeted query families and that replay returned 489 unique arXiv IDs. These are retrieval candidates, not final inclusions.

## Independent checks

- Historical exports: the 1,679-row original input (blob 273c60c0b661fbb5f1267f507d27437a0078fbf4) and 5,151 raw rows across eight topic branches. Of 75 logged searches, 66 reached a configured cap and three OpenAlex calls returned HTTP 429.
- Initial benchmark: 11 of 28 targeted works appeared in the historical exports. The pilot recovered 10 of the 17 old misses, counting the StepCoder venue alias.
- Gemini Deep Research: 45 public references checked against primary metadata. The stricter retrieval comparison uses 37 topical candidates, with six controls and two expert-iteration papers tracked separately. The old exports found 12; the arXiv pilot recovered 13 more; 12 still had no match across the checked exports. This compares a targeted set, not the full literature.

The CSVs retain the original and pilot matches. The query log gives exact queries, completion status and counts. No private account or research links are required.

## Run

From this folder, run `python -m unittest -v`. For a fresh collection use `python retrieve_arxiv.py --help`. A nonzero exit status or failed query log means the export is partial.

Before restarting screening, rerun remaining capped or failed searches, search relevant venues and citations, and measure coverage against a fresh set that was not used to tune the queries. Do not report seed recovery as exhaustive coverage.
