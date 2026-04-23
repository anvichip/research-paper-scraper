# Research Paper Scraper

A precision-focused Python scraper for finding papers on reinforcement-learning-based LLM training, including RL fine-tuning, in-context RL, and reinforcement pre-training.

## Defaults

- Primary sources: `arxiv`, `dblp`
- Noisy sources: `google_scholar`, `researchgate` are opt-in
- API-backed source/enrichment: `openalex` is enabled only when `OPENALEX_API_KEY` is set
- Default filter window: `2020+`
- Filtering requires LLM evidence, RL evidence, and training-mode evidence

## Outputs

Running `python main.py` writes three CSVs:

- `papers_raw.csv`: deduplicated scraped records after optional enrichment
- `papers_filtered.csv`: records that pass relevance scoring
- `papers_rejected.csv`: records that were dropped, with rejection reasons

Each row keeps the base paper fields plus audit metadata such as `doi`, `venue`, `citation_count`, `match_score`, `match_reasons`, `rejection_reason`, and `raw_query`.

## Configuration

The default search profile lives in `models/search_profile.py`.

Environment variables:

- `INCLUDE_NOISY_SOURCES=1` to include Google Scholar and ResearchGate
- `OPENALEX_API_KEY=<key>` to enable OpenAlex as a source and enricher
- `CROSSREF_MAILTO=<email>` to send a polite user agent with Crossref requests
- `OLLAMA_FILTER=1` to enable second-pass local model review for ambiguous papers
- `OLLAMA_MODEL=granite4:3b` to choose the local review model
- `OLLAMA_HOST=http://127.0.0.1:11434` to point at a local Ollama server

## Project Structure

```text
scrapers/       Source-specific retrieval logic
models/         Shared data models and search profile
utils/          Query builders, filtering, enrichment, deduplication
tests/          Query, filtering, and pipeline tests
main.py         Pipeline entry point
```

## Usage

Install the required Python dependencies for the sources you want to use, then run:

```bash
python main.py
```

To customize the profile or source selection in code:

```python
from main import run_pipeline
from models.search_profile import SearchProfile

profile = SearchProfile.default()
results = run_pipeline(
    profile,
    sources=["arxiv", "dblp"],
    options={"include_noisy_sources": False, "save_outputs": True},
)
```

To start from a legacy keyword list while still avoiding the worst broad terms in query construction:

```python
from main import run_pipeline
from models.search_profile import SearchProfile

keywords = [
    "Reinforcement Learning in LLMs",
    "In-context Reinforcement Learning",
    "Reinforcement Learning Fine-tuning",
    "Reinforcement Pre-Training",
    "RPT",
    "RL",
]

profile = SearchProfile.from_keywords(keywords, year_min=2020)
results = run_pipeline(profile, sources=["arxiv", "dblp"])
```

`RPT` is treated as reinforcement pre-training intent, and bare `RL` is ignored for query building because it is too noisy.

To enable the local second-pass reviewer for borderline papers:

```bash
OLLAMA_FILTER=1 OLLAMA_MODEL=granite4:3b python main.py
```

## Notes

- arXiv queries are fielded and category-constrained to `cs.CL`, `cs.AI`, and `cs.LG`.
- DBLP queries use narrow exact-word matching rather than broad free-text search.
- Google Scholar and ResearchGate remain fragile and are disabled by default.
- Deduplication is title-based and keeps the richer metadata when two records collide.
