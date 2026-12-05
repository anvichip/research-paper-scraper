# Section 8 and appendices · Open problems, frameworks, benchmarks

Candidate papers for the RL-for-LLMs survey. The cutoff was November 30,
2026. OpenAlex filtered on indexed publication date and arXiv filtered on
submission date. Results may include preprints. arXiv
and Crossref queries started on January 1, 2017, while OpenAlex queries used
no lower date bound. Crossref supplied a supplementary bibliographic search.

| Source | Raw hits | Queries still failed |
| --- | ---: | ---: |
| OpenAlex | 90 | 0 |
| arXiv | 395 | 0 |
| Crossref | 45 | 0 |

There are **468** candidates after normalized-title deduplication
within this branch. A paper can appear on multiple topic branches.
Candidates still need eligibility and version checks.

- `papers.csv` preserves each source and query match.
- `papers_dedup.csv` retains the first matching record by normalized title,
  fills missing metadata from matching records, and lists matched sources.
  Its query column shows the first matching query.
- `search_log.csv` records exact queries, timestamps, caps, and errors, including retried requests.
  OpenAlex was capped at 30 records per query, arXiv at 200, and Crossref at 15. A run
  reaching its cap may have further matches.
