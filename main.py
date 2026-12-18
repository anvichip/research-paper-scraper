import argparse
import csv
from datetime import date, datetime, timezone
from pathlib import Path

from models.paper import Paper
from survey_retrieval import IncompleteArxivSearch, export_unique_arxiv_ids
from utils.duplicates import remove_duplicates_by_title


SOURCE_MODULES = {
    "openalex": ("scrapers.openalex", "OpenAlexScraper"),
    "arxiv": ("survey_retrieval", "PaginatedArxivScraper"),
    "dblp": ("scrapers.dblp", "DBLPScraper"),
    "google_scholar": ("scrapers.google_scholar", "GoogleScholarScraper"),
    "researchgate": ("scrapers.researchgate", "ResearchGateScraper"),
}


def load_scraper(source, **options):
    from importlib import import_module

    module, class_name = SOURCE_MODULES[source]
    return getattr(import_module(module), class_name)(**options)


def run_pipeline(keywords, sources, *, search_log=None, matches=None, source_options=None):
    source_options = source_options or {}
    sources = list(dict.fromkeys(sources))
    scrapers = {}
    all_papers = []
    for keyword in keywords:
        for source in sources:
            started_at = datetime.now(timezone.utc).isoformat()
            error = ""
            try:
                options = source_options.get(source, {})
                if source not in scrapers:
                    scrapers[source] = load_scraper(source, **options)
                papers = scrapers[source].search(keyword)
            except IncompleteArxivSearch as exc:
                papers = exc.papers
                error = str(exc)
                print(f"Error in {source} for {keyword!r}: {error}")
            except Exception as exc:
                papers = []
                error = str(exc) or type(exc).__name__
                print(f"Error in {source} for {keyword!r}: {error}")
            all_papers.extend(papers)
            if matches is not None:
                matches.extend((paper, keyword, "partial" if error else "complete") for paper in papers)
            if search_log is not None:
                search_log.append({
                    "started_at_utc": started_at,
                    "source": source,
                    "query": keyword,
                    "retrieved_count": len(papers),
                    "requested_limit": options.get("limit"),
                    "publication_cutoff": options.get("cutoff"),
                    "limit_reached": len(papers) == options.get("limit"),
                    "query_status": "partial" if error and papers else "failed" if error else "complete",
                    "error": error,
                })
    return all_papers


def save_to_csv(papers, filename="papers.csv", *, matches=None):
    fields = list(Paper("", [], "", "", "", None).to_dict())
    rows = (paper.to_dict() for paper in papers)
    if matches is not None:
        fields.extend(("query", "query_status"))
        rows = (dict(paper.to_dict(), query=query, query_status=status) for paper, query, status in matches)
    with open(filename, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Collect candidate research papers.")
    parser.add_argument("--query", action="append", help="Repeat for multiple queries.")
    parser.add_argument("--survey-arxiv", action="store_true", help="Use the built-in survey search families; no screening.")
    parser.add_argument("--arxiv-since", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--arxiv-cutoff", type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--source", action="append", choices=SOURCE_MODULES, help="Repeat for multiple sources.")
    parser.add_argument("--output-dir", type=Path, default=Path("."))
    parser.add_argument("--openalex-limit", type=int, default=500)
    parser.add_argument("--openalex-cutoff", type=date.fromisoformat, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.openalex_limit < 1:
        parser.error("--openalex-limit must be positive")

    if args.arxiv_since and args.arxiv_cutoff and args.arxiv_since > args.arxiv_cutoff:
        parser.error("--arxiv-since must be on or before --arxiv-cutoff")
    if args.survey_arxiv:
        if args.source and args.source != ["arxiv"]:
            parser.error("--survey-arxiv is arXiv-only; run other sources separately")
        if args.output_dir.resolve() == Path(".").resolve():
            parser.error("Give --survey-arxiv a fresh --output-dir; existing corpus files must not be overwritten")
        from survey_retrieval import SURVEY_QUERIES
        args.query = [q for _,q in SURVEY_QUERIES] + (args.query or [])
        args.source = ["arxiv"]
        args.arxiv_cutoff = args.arxiv_cutoff or date(2026, 11, 30)
    if not args.query:
        parser.error("use --query or --survey-arxiv")
    if args.survey_arxiv and args.output_dir.exists():
        parser.error("Survey retrieval requires a fresh --output-dir")
    search_log = []
    matches = []
    papers = run_pipeline(
        args.query, args.source or ["arxiv", "dblp"], search_log=search_log, matches=matches,
        source_options={
            "openalex": {"limit": args.openalex_limit, "cutoff": args.openalex_cutoff},
            "arxiv": {"since": args.arxiv_since, "cutoff": args.arxiv_cutoff,
                      "audit_dir": args.output_dir / "arxiv-audit"},
        },
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = args.output_dir / "papers.csv"
    save_to_csv(papers, raw_path, matches=matches)
    dedup_path = args.output_dir / "papers_dedup.csv"
    if set(args.source or []) == {"arxiv"}:
        count = export_unique_arxiv_ids(raw_path, dedup_path)
        print(f"Preserved {count} arXiv identities in {dedup_path}")
    else:
        remove_duplicates_by_title(raw_path, dedup_path)
    with (args.output_dir / "search_log.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=search_log[0].keys())
        writer.writeheader()
        writer.writerows(search_log)
    return int(any(entry["error"] for entry in search_log))


if __name__ == "__main__":
    raise SystemExit(main())
