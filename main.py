import argparse
import csv
import re
from datetime import date, datetime, timezone
from pathlib import Path

from models.paper import Paper
from utils.duplicates import remove_duplicates_by_title


SUBMITTED_DATE_PATTERN = re.compile(
    r"submittedDate:\[(?P<start>\d{12}) TO (?P<end>\d{12})\]"
)


SOURCE_MODULES = {
    "openalex": ("scrapers.openalex", "OpenAlexScraper"),
    "arxiv": ("scrapers.arxiv", "ArxivScraper"),
    "dblp": ("scrapers.dblp", "DBLPScraper"),
    "google_scholar": ("scrapers.google_scholar", "GoogleScholarScraper"),
    "researchgate": ("scrapers.researchgate", "ResearchGateScraper"),
}


def split_arxiv_query_by_year(query):
    matches = list(SUBMITTED_DATE_PATTERN.finditer(query))
    if len(matches) != 1:
        raise ValueError("Yearly arXiv search requires exactly one submittedDate range")

    match = matches[0]
    start = datetime.strptime(match.group("start"), "%Y%m%d%H%M")
    end = datetime.strptime(match.group("end"), "%Y%m%d%H%M")
    if start > end:
        raise ValueError("submittedDate range start must not be after its end")

    yearly_queries = []
    for year in range(start.year, end.year + 1):
        year_start = f"{year}01010000"
        year_end = f"{year}12312359"
        bucket_start = max(match.group("start"), year_start)
        bucket_end = min(match.group("end"), year_end)
        date_filter = f"submittedDate:[{bucket_start} TO {bucket_end}]"
        yearly_queries.append(query[:match.start()] + date_filter + query[match.end():])
    return yearly_queries


def load_scraper(source, **options):
    from importlib import import_module

    module, class_name = SOURCE_MODULES[source]
    return getattr(import_module(module), class_name)(**options)


def run_pipeline(
    keywords,
    sources,
    *,
    search_log=None,
    matches=None,
    source_options=None,
    arxiv_yearly=False,
):
    source_options = source_options or {}
    sources = list(dict.fromkeys(sources))
    scrapers = {}
    all_papers = []
    for keyword in keywords:
        for source in sources:
            options = source_options.get(source, {})
            queries = (
                split_arxiv_query_by_year(keyword)
                if source == "arxiv" and arxiv_yearly
                else [keyword]
            )
            for source_query in queries:
                started_at = datetime.now(timezone.utc).isoformat()
                error = ""
                try:
                    if source not in scrapers:
                        scrapers[source] = load_scraper(source, **options)
                    papers = scrapers[source].search(source_query)
                except Exception as exc:
                    papers = []
                    error = str(exc) or type(exc).__name__
                    print(f"Error in {source} for {source_query!r}: {error}")
                all_papers.extend(papers)
                if matches is not None:
                    matches.extend((paper, source_query) for paper in papers)
                if search_log is not None:
                    search_log.append({
                        "started_at_utc": started_at,
                        "source": source,
                        "query": source_query,
                        "retrieved_count": len(papers),
                        "requested_limit": options.get("limit"),
                        "publication_cutoff": options.get("cutoff"),
                        "limit_reached": options.get("limit") is not None
                        and len(papers) >= options["limit"],
                        "error": error,
                    })
    return all_papers


def save_to_csv(papers, filename="papers.csv", *, matches=None):
    fields = list(Paper("", [], "", "", "", None).to_dict())
    rows = (paper.to_dict() for paper in papers)
    if matches is not None:
        fields.append("query")
        rows = (dict(paper.to_dict(), query=query) for paper, query in matches)
    with open(filename, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Collect candidate research papers.")
    parser.add_argument("--query", action="append", required=True, help="Repeat for multiple queries.")
    parser.add_argument("--source", action="append", choices=SOURCE_MODULES, help="Repeat for multiple sources.")
    parser.add_argument("--output-dir", type=Path, default=Path("."))
    parser.add_argument("--arxiv-limit", type=int, default=200)
    parser.add_argument("--arxiv-timeout", type=float, default=30)
    parser.add_argument(
        "--arxiv-yearly",
        action="store_true",
        help="Split each arXiv submittedDate range into one query per calendar year.",
    )
    parser.add_argument("--openalex-limit", type=int, default=500)
    parser.add_argument("--openalex-cutoff", type=date.fromisoformat, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.arxiv_limit < 1:
        parser.error("--arxiv-limit must be positive")
    if args.arxiv_timeout <= 0:
        parser.error("--arxiv-timeout must be positive")
    if args.openalex_limit < 1:
        parser.error("--openalex-limit must be positive")

    sources = args.source or (["arxiv"] if args.arxiv_yearly else ["arxiv", "dblp"])
    if args.arxiv_yearly and "arxiv" not in sources:
        parser.error("--arxiv-yearly requires --source arxiv")
    if args.arxiv_yearly:
        try:
            for query in args.query:
                split_arxiv_query_by_year(query)
        except ValueError as exc:
            parser.error(str(exc))

    search_log = []
    matches = []
    papers = run_pipeline(
        args.query,
        sources,
        search_log=search_log,
        matches=matches,
        source_options={
            "arxiv": {"limit": args.arxiv_limit, "timeout": args.arxiv_timeout},
            "openalex": {"limit": args.openalex_limit, "cutoff": args.openalex_cutoff},
        },
        arxiv_yearly=args.arxiv_yearly,
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = args.output_dir / "papers.csv"
    save_to_csv(papers, raw_path, matches=matches)
    remove_duplicates_by_title(raw_path, args.output_dir / "papers_dedup.csv")
    with (args.output_dir / "search_log.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=search_log[0].keys())
        writer.writeheader()
        writer.writerows(search_log)
    return int(any(entry["error"] for entry in search_log))


if __name__ == "__main__":
    raise SystemExit(main())
