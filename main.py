import csv
import os
from typing import Any

from models.paper import Paper
from models.search_profile import SearchProfile
from utils.duplicates import deduplicate_papers
from utils.enrichment import CrossrefEnricher, OpenAlexEnricher, enrich_papers
from utils.filtering import score_and_filter_papers
from utils.review import OllamaPaperReviewer, review_with_model


def parse_bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def resolve_options(options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = dict(options or {})
    options.setdefault(
        "include_noisy_sources",
        parse_bool_env("INCLUDE_NOISY_SOURCES", default=False),
    )
    options.setdefault("openalex_api_key", os.getenv("OPENALEX_API_KEY"))
    options.setdefault("crossref_mailto", os.getenv("CROSSREF_MAILTO"))
    options.setdefault("enrich", True)
    options.setdefault("save_outputs", True)
    options.setdefault(
        "ollama_filter",
        parse_bool_env("OLLAMA_FILTER", default=False),
    )
    options.setdefault("ollama_model", os.getenv("OLLAMA_MODEL", "granite4:3b"))
    options.setdefault("ollama_host", os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    options.setdefault("ollama_review_accept_score_max", 35)
    return options


def build_scrapers(
    include_noisy_sources: bool = False,
    openalex_api_key: str | None = None,
) -> dict[str, Any]:
    from scrapers.arxiv import ArxivScraper
    from scrapers.dblp import DBLPScraper

    scrapers: dict[str, Any] = {
        "arxiv": ArxivScraper(),
        "dblp": DBLPScraper(),
    }

    if include_noisy_sources:
        from scrapers.google_scholar import GoogleScholarScraper
        from scrapers.researchgate import ResearchGateScraper

        scrapers["google_scholar"] = GoogleScholarScraper()
        scrapers["researchgate"] = ResearchGateScraper()

    if openalex_api_key:
        from scrapers.openalex import OpenAlexScraper

        scrapers["openalex"] = OpenAlexScraper(api_key=openalex_api_key)

    return scrapers


def build_enrichers(options: dict[str, Any]) -> list[Any]:
    if "enrichers" in options:
        return list(options["enrichers"])

    enrichers: list[Any] = []

    if options.get("enrich"):
        if options.get("openalex_api_key"):
            enrichers.append(OpenAlexEnricher(api_key=options["openalex_api_key"]))

        enrichers.append(CrossrefEnricher(mailto=options.get("crossref_mailto")))

    return enrichers


def default_sources(profile: SearchProfile, options: dict[str, Any]) -> list[str]:
    sources = list(profile.primary_sources)

    if options.get("include_noisy_sources"):
        sources.extend(profile.noisy_sources)

    if options.get("openalex_api_key"):
        sources.append("openalex")

    return sources


def build_reviewer(options: dict[str, Any]) -> OllamaPaperReviewer | Any | None:
    if "paper_reviewer" in options:
        return options["paper_reviewer"]

    if not options.get("ollama_filter"):
        return None

    return OllamaPaperReviewer(
        model=options["ollama_model"],
        host=options["ollama_host"],
    )


def save_to_csv(papers: list[Paper], filename: str) -> None:
    with open(filename, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=Paper.csv_headers())
        writer.writeheader()
        for paper in papers:
            writer.writerow(paper.to_dict())

    print(f"Saved {len(papers)} rows to {filename}")


def run_pipeline(
    profile: SearchProfile,
    sources: list[str] | None = None,
    options: dict[str, Any] | None = None,
) -> dict[str, list[Paper]]:
    options = resolve_options(options)
    scrapers = options.get("scrapers") or build_scrapers(
        include_noisy_sources=options["include_noisy_sources"],
        openalex_api_key=options["openalex_api_key"],
    )

    if sources is None:
        sources = default_sources(profile, options)

    all_papers: list[Paper] = []

    for source in sources:
        scraper = scrapers.get(source)

        if scraper is None:
            print(f"Skipping unavailable source: {source}")
            continue

        try:
            papers = scraper.search(profile, options=options)
            all_papers.extend(papers)
            print(f"[{source}] collected {len(papers)} papers")
        except Exception as exc:
            print(f"Error in {source}: {exc}")

    raw_papers = deduplicate_papers(all_papers)
    enrichers = build_enrichers(options)

    if enrichers:
        enrich_papers(raw_papers, profile, enrichers)

    filtered_papers, rejected_papers = score_and_filter_papers(raw_papers, profile)
    reviewer = build_reviewer(options)

    if reviewer is not None:
        filtered_papers, rejected_papers = review_with_model(
            filtered_papers,
            rejected_papers,
            profile,
            reviewer,
            options=options,
        )

    results = {
        "raw": raw_papers,
        "filtered": filtered_papers,
        "rejected": rejected_papers,
    }

    if options.get("save_outputs", True):
        save_to_csv(results["raw"], "papers_raw.csv")
        save_to_csv(results["filtered"], "papers_filtered.csv")
        save_to_csv(results["rejected"], "papers_rejected.csv")

    return results


if __name__ == "__main__":
    profile = SearchProfile.default()
    options = resolve_options()

    results = run_pipeline(profile, options=options)
    print(
        "Collected "
        f"{len(results['raw'])} raw, "
        f"{len(results['filtered'])} filtered, "
        f"{len(results['rejected'])} rejected papers"
    )
