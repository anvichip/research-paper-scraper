from __future__ import annotations

import html
import re
from urllib.parse import quote

from models.paper import Paper
from models.search_profile import SearchProfile
from utils.http import APIClient


def _normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None

    cleaned = doi.strip()
    cleaned = re.sub(r"^https?://doi\.org/", "", cleaned, flags=re.IGNORECASE)
    return cleaned or None


def _choose_best_title_match(items: list[dict], title: str) -> dict | None:
    target = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", title.lower())).strip()
    if not items:
        return None

    for item in items:
        candidate_title = (
            item.get("display_name")
            or item.get("title")
            or item.get("message", {}).get("title", [""])
        )

        if isinstance(candidate_title, list):
            candidate_title = candidate_title[0] if candidate_title else ""

        candidate = re.sub(
            r"\s+",
            " ",
            re.sub(r"[^\w\s]", " ", (candidate_title or "").lower()),
        ).strip()

        if candidate == target and candidate:
            return item

    return items[0]


def _clean_crossref_abstract(abstract: str | None) -> str:
    if not abstract:
        return ""

    abstract = re.sub(r"<[^>]+>", " ", abstract)
    abstract = html.unescape(abstract)
    return re.sub(r"\s+", " ", abstract).strip()


def _extract_crossref_year(message: dict) -> int | None:
    for key in ("published-print", "published-online", "issued", "created"):
        date_parts = message.get(key, {}).get("date-parts", [])
        if date_parts and date_parts[0]:
            try:
                return int(date_parts[0][0])
            except (TypeError, ValueError):
                continue
    return None


class OpenAlexEnricher:
    def __init__(self, api_key: str, client: APIClient | None = None):
        self.api_key = api_key
        self.client = client or APIClient()
        self.base_url = "https://api.openalex.org/works"

    def enrich(self, paper: Paper, profile: SearchProfile) -> Paper:
        try:
            record = self._lookup_by_title(paper.title, profile.year_min)
        except Exception:
            return paper

        if record:
            self._apply_record(paper, record)
        return paper

    def _lookup_by_title(self, title: str, year_min: int) -> dict | None:
        params = {
            "search": title,
            "filter": (
                f"from_publication_date:{year_min}-01-01,"
                "language:en,"
                "is_retracted:false"
            ),
            "per-page": 5,
            "api_key": self.api_key,
        }

        data = self.client.get_json(self.base_url, params=params)
        return _choose_best_title_match(data.get("results", []), title)

    def _apply_record(self, paper: Paper, record: dict) -> None:
        if not paper.abstract:
            paper.abstract = reconstruct_abstract(record.get("abstract_inverted_index"))

        if not paper.venue:
            paper.venue = (
                record.get("primary_location", {})
                .get("source", {})
                .get("display_name")
            )

        if not paper.url:
            paper.url = (
                record.get("primary_location", {}).get("landing_page_url")
                or record.get("id", "")
            )

        if paper.year is None:
            paper.year = record.get("publication_year")

        if not paper.doi:
            paper.doi = record.get("doi")

        if paper.citation_count is None:
            paper.citation_count = record.get("cited_by_count")


def reconstruct_abstract(inverted_index: dict | None) -> str:
    if not inverted_index:
        return ""

    length = 0
    for positions in inverted_index.values():
        if positions:
            length = max(length, max(positions) + 1)

    words = [""] * length

    for word, positions in inverted_index.items():
        for position in positions:
            if 0 <= position < length:
                words[position] = word

    return " ".join(word for word in words if word)


class CrossrefEnricher:
    def __init__(self, mailto: str | None = None, client: APIClient | None = None):
        headers = {
            "User-Agent": (
                f"research-paper-scraper/1.0 ({mailto})"
                if mailto
                else "research-paper-scraper/1.0"
            )
        }
        self.client = client or APIClient(headers=headers)
        self.base_url = "https://api.crossref.org/works"

    def enrich(self, paper: Paper, profile: SearchProfile) -> Paper:
        record = None

        if paper.doi:
            record = self._lookup_by_doi(paper.doi)

        if record is None and (not paper.abstract or not paper.venue):
            record = self._lookup_by_title(paper.title, profile.year_min)

        if record:
            self._apply_record(paper, record)

        return paper

    def _lookup_by_doi(self, doi: str) -> dict | None:
        normalized = _normalize_doi(doi)
        if not normalized:
            return None

        try:
            data = self.client.get_json(f"{self.base_url}/{quote(normalized, safe='')}")
        except Exception:
            return None

        return data.get("message")

    def _lookup_by_title(self, title: str, year_min: int) -> dict | None:
        params = {
            "query.title": title,
            "rows": 5,
            "filter": f"from-pub-date:{year_min}-01-01",
        }

        try:
            data = self.client.get_json(self.base_url, params=params)
        except Exception:
            return None

        items = data.get("message", {}).get("items", [])
        return _choose_best_title_match(items, title)

    def _apply_record(self, paper: Paper, message: dict) -> None:
        titles = message.get("title", [])
        if not paper.title and titles:
            paper.title = titles[0]

        if not paper.abstract:
            paper.abstract = _clean_crossref_abstract(message.get("abstract"))

        if not paper.venue:
            container_titles = message.get("container-title", [])
            paper.venue = container_titles[0] if container_titles else None

        if paper.year is None:
            paper.year = _extract_crossref_year(message)

        if not paper.doi:
            paper.doi = _normalize_doi(message.get("DOI"))

        if not paper.url:
            paper.url = message.get("URL", "")

        if paper.citation_count is None:
            paper.citation_count = message.get("is-referenced-by-count")

        if not paper.authors:
            authors = []
            for author in message.get("author", []):
                given = author.get("given", "").strip()
                family = author.get("family", "").strip()
                full_name = " ".join(part for part in [given, family] if part)
                if full_name:
                    authors.append(full_name)
            paper.authors = authors


def enrich_papers(
    papers: list[Paper],
    profile: SearchProfile,
    enrichers: list[object],
) -> None:
    for paper in papers:
        for enricher in enrichers:
            should_run = False

            if isinstance(enricher, OpenAlexEnricher):
                should_run = (
                    not paper.abstract or not paper.venue or paper.citation_count is None
                )
            elif isinstance(enricher, CrossrefEnricher):
                should_run = not paper.abstract or not paper.venue
            else:
                should_run = not paper.abstract or not paper.venue

            if not should_run:
                continue

            try:
                enricher.enrich(paper, profile)
            except Exception as exc:
                print(f"Enrichment failed for '{paper.title}': {exc}")
