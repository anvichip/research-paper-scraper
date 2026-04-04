# Research Paper Scraper

A modular Python-based scraper to collect research papers from multiple sources and store them in a csv file.

## Sources

* Scrapes papers from multiple sources:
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

## ⚙️ Usage

1. Add your queries and sources in `main.py`:

```python
keywords = ["LLM hallucination"]
sources = ["arxiv", "dblp"]
```

2. Run the scraper:

```bash
python main.py
```

3. Output:

* `papers.csv` - contains the complete list of scraped papers
* `papers_dedup.csv` - contains the csv file with duplicate papers dropped

## Deduplication

Removes duplicate papers by normalizing titles (case-insensitive, punctuation removed).

---
