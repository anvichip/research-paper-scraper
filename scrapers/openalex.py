import os
from urllib.parse import urlparse

import requests

from models.paper import Paper
from scrapers.base import BaseScraper


def decode_abstract(index):
    words = [(position, word) for word, positions in (index or {}).items()
             for position in positions]
    return " ".join(word for _, word in sorted(words))


class OpenAlexScraper(BaseScraper):
    def __init__(self, *, limit=500, cutoff=None):
        self.limit = limit
        self.cutoff = cutoff
        self.session = requests.Session()
        if key := os.environ.get("OPENALEX_API_KEY"):
            self.session.headers["Authorization"] = f"Bearer {key}"

    def search(self, query):
        params = {
            "search.title_abstract_keywords": query,
            "select": "id,doi,display_name,authorships,abstract_inverted_index,publication_date,publication_year,primary_location,open_access",
            "cursor": "*",
        }
        if self.cutoff:
            params["filter"] = f"to_publication_date:{self.cutoff}"
        papers = []
        while len(papers) < self.limit:
            params["per_page"] = min(100, self.limit - len(papers))
            response = self.session.get("https://api.openalex.org/works", params=params, timeout=30)
            response.raise_for_status()
            page = response.json()
            results = page["results"]
            papers.extend(self.parse_work(work) for work in results)
            cursor = page["meta"].get("next_cursor")
            if not results or not cursor or len(papers) >= self.limit:
                break
            if cursor == params["cursor"]:
                raise RuntimeError("OpenAlex repeated its pagination cursor")
            params["cursor"] = cursor
        return papers

    @staticmethod
    def parse_work(work):
        location = work.get("primary_location") or {}
        venue = (location.get("source") or {}).get("display_name") or ""
        doi = work.get("doi") or ""
        if urlparse(doi).hostname in {"doi.org", "dx.doi.org"}:
            doi = urlparse(doi).path.lstrip("/")
        return Paper(
            title=work.get("display_name") or "",
            authors=[entry["author"]["display_name"] for entry in work.get("authorships", [])],
            abstract=decode_abstract(work.get("abstract_inverted_index")),
            source="openalex",
            url=location.get("landing_page_url") or work["id"],
            year=work.get("publication_year"),
            doi=doi,
            publication_date=work.get("publication_date"),
            venue=venue,
            openalex_id=work["id"],
            open_access_url=(work.get("open_access") or {}).get("oa_url"),
        )
