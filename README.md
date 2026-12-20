# Research Paper Scraper

A modular Python-based scraper to collect research papers from multiple sources and store them in a csv file.

## Sources

* Scrapes papers from multiple sources:
  * OpenAlex
  * arXiv
  * DBLP
  * Google Scholar
  * ResearchGate
  * Scholar Commons
* Unified `Paper` schema across all sources
* Duplicate removal based on title normalization


## Project Structure

```
scrapers/       # Source-specific scrapers
models/         # Paper schema
utils/          # Helpers (parsers, HTTP, etc.)
main.py         # Entry point
```

## Usage

Install the API dependencies with `python -m pip install arxiv requests`.
Install `beautifulsoup4` as well if you select Google Scholar.

```bash
python main.py --source arxiv \
  --query '(ti:"reinforcement learning" OR abs:"reinforcement learning") AND (ti:"language model" OR abs:"language model") AND submittedDate:[199101010000 TO 202611302359]' \
  --output-dir survey-search
```

Repeat `--query` for additional searches. Repeat `--source` to use multiple
sources. The defaults are arXiv and DBLP. Query syntax is source-specific,
so use separate output directories for searches that use different syntax.

- `papers.csv` contains all retrieved candidate records.
- `papers_dedup.csv` contains one record per normalized title.
- `search_log.csv` records the submitted query, UTC start time, returned
  count, and any exception surfaced by the adapter. The command exits with
  status 1 if a search raises an exception, while saving successful results.

The arXiv adapter returns up to 200 records per query by default. Use
`--arxiv-limit 50 --arxiv-yearly` to split a query's `submittedDate` range into
calendar-year requests, each capped at 50 results. The search log records each
year-specific query and marks queries that reach the cap; a capped year may
still have additional matches. arXiv requests are spaced five seconds apart to
reduce rate-limit responses. Set `--arxiv-timeout` to bound each HTTP request
(default 30 seconds). DBLP requests up to 100 records. The example filters
arXiv submissions through November 30, 2026 UTC.
DBLP returns year-level metadata here, so verify dates for cutoff-year records
during screening. Review duplicate versions and venue eligibility manually
before counting included studies. The Google Scholar and ResearchGate adapters
can return empty results on provider failures, so verify those runs separately.

## Deduplication

Removes duplicate papers by normalizing titles (case-insensitive, punctuation removed).

---

## Survey search workflow

Start with OpenAlex for broad discovery and arXiv for preprints. Use DBLP
and the proceedings of the target venues to verify publication status and
check coverage. Keep one output directory per source and run so the search
log and raw matches stay available for screening.

```bash
python main.py --source openalex \
  --openalex-cutoff 2026-11-30 --openalex-limit 500 \
  --query '"reinforcement learning" AND ("large language model" OR LLM)' \
  --query '"verifiable rewards" OR RLVR OR GRPO' \
  --query '("policy optimization" OR RLVR) AND ("entropy collapse" OR generalization OR scaling)' \
  --query '("reinforcement learning" OR RLVR) AND ("tool use" OR "multi-turn" OR "reward hacking")' \
  --output-dir survey-search/openalex
```

These queries are starting points. Check whether they retrieve known papers
such as InstructGPT, DeepSeek-R1, and DAPO, then log any query revisions. The
OpenAlex cutoff uses the publication date in its index. Check earliest
public versions manually where a preprint and proceedings entry straddle
the cutoff. An optional `OPENALEX_API_KEY` environment variable supplies
authentication. The search log flags runs that hit the configured cap.
Split capped queries by research question or date before using them to
estimate coverage. Raw CSV rows retain their matching query, and OpenAlex
rows include DOI, OpenAlex ID, venue, publication date, and an open-access
link when available.

Use the screened primary-search papers as seeds for backward and forward
citation searching. Record the seed IDs, citation index, direction, search
date, and counts for this supplementary pass. Apply the same cutoff and
eligibility criteria to those results. See the [TARCiS statement](https://www.bmj.com/content/385/bmj-2023-078384)
and [PRISMA-S](https://doi.org/10.1186/s13643-020-01542-z).

### Tools reviewed

| Tool | Fit for this survey |
| --- | --- |
| [PyAlex](https://github.com/J535D165/pyalex) | General-purpose OpenAlex client. This repo uses the same public API directly with its existing HTTP dependency and logs each search in the survey CSV format. |
| [paperscraper](https://github.com/jannisborn/paperscraper) | Useful for arXiv and several biomedical repositories, including bulk metadata snapshots. The existing arXiv adapter already covers preprint discovery for this project. |
| [PaperSeek](https://github.com/paperseek/paperseek) | Interactive discovery and citation expansion across sources. Useful for exploring terminology and related papers before recording repeatable source-specific queries. |
| [Paperfetcher](https://paperfetcher.github.io/) | Venue handsearching and citation searching for a supplementary pass. |
| [LitStudy](https://github.com/NLeSC/litstudy) | Notebook-based analysis and annotation of retrieved collections. |
| [ASReview](https://github.com/asreview/asreview) | Active-learning prioritization for title and abstract screening once the candidate CSV has been collected. |

Provider documentation for this adapter is in the [OpenAlex API reference](https://help.openalex.org/api/llm-quick-reference/).

### LLM-assisted screening

To screen the combined deduplicated list for papers directly relevant to
reinforcement learning for LLMs, set an Anthropic API key and run:

```bash
export ANTHROPIC_API_KEY="your-api-key"
python filter_relevant_papers.py
```

The script reads `survey-search/all_categories_dedup.csv` and writes
`survey-search/all_categories_relevant.csv`. It uses Claude Haiku 5.5 for
cost-efficient classification in batches of 30, preserves the source columns,
and adds a `relevance_reason` column. A processing log is written to
`survey-search/all_categories_relevant.log` by default; it records run settings,
batch progress, retries, and failures. Set `--log` to choose another path.
The API key is read from the environment; it is never stored in the repository.
HTTPS certificate verification uses the installed `certifi` CA bundle; set
`SSL_CERT_FILE` if your network requires a custom trusted CA bundle.
Override the input, output, or model with `--input`, `--output`, or `--model`.
Structured JSON output is requested from the API; if a response still cannot be
validated, the script retries that batch as smaller batches. Completed batches
are checkpointed in `survey-search/all_categories_relevant.progress.json` and
resumed automatically after a failed run, provided the input, model, and
screening prompt still match. Model screening is a triage aid, not a substitute
for manual eligibility and version checks.

To map those selected papers to the survey-outline sections in the current
skeleton, run the second-stage filter:

```bash
python filter_survey_skeleton.py --batch-size 20 --max-per-batch 4
```

It reads `survey-search/all_categories_relevant.csv` and writes
`survey-search/skeleton_relevant_papers.csv`. By default it keeps at most the
four highest-fit papers from each 20-paper API request batch. It still screens
every input paper; the cap limits the saved output, not the number of papers
sent for screening. With 1,665 papers, the default 84 batches yield no more
than 336 saved papers. `skeleton_fit_score` is the model's 0–5 fit rating, not
a probability; ties are broken by the number of matched sections and then by
input order. The output also adds `skeleton_sections` (section codes) and
`skeleton_section_reasons` (JSON section-by-section justifications). Completed
batches are checkpointed and resumed automatically after failures. Use
`--input`, `--output`, `--model`, `--batch-size`, `--max-per-batch`, or `--log`
to override defaults. This is a section-mapping aid; review each match against
the paper itself before citing or including it in the survey.

The current generated output contains 336 papers from 1,665 candidates; this
count can change if the input, model, or per-batch settings change.
