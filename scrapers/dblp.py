from models.paper import Paper
from scrapers.base import BaseScraper
from utils.http import APIClient
from utils.query_builders import build_dblp_queries


def parse_dblp_hit(hit: dict, raw_query: str) -> Paper | None:
    try:
        info = hit.get("info", {})
        title = info.get("title", "").strip()

        authors_data = info.get("authors", {}).get("author", [])
        authors = []

        if isinstance(authors_data, list):
            for author in authors_data:
                if isinstance(author, dict):
                    authors.append(author.get("text", ""))
                elif isinstance(author, str):
                    authors.append(author)
        elif isinstance(authors_data, dict):
            authors.append(authors_data.get("text", ""))

        year = info.get("year")
        year = int(year) if year else None

        doi = info.get("doi")
        venue = info.get("venue")
        url = info.get("ee") or info.get("url") or ""

        return Paper(
            title=title,
            authors=authors,
            abstract="",
            source="dblp",
            url=url,
            year=year,
            doi=doi,
            venue=venue,
            raw_query=raw_query,
        )
    except Exception as exc:
        print(f"DBLP parse error: {exc}")
        return None


class DBLPScraper(BaseScraper):
    name = "dblp"

    def __init__(self):
        self.client = APIClient()

    def build_queries(self, profile):
        return build_dblp_queries(profile)

    def search_query(self, query, profile, options=None):
        url = "https://dblp.org/search/publ/api"
        params = {"q": query, "format": "json", "h": 50}
        response = self.client.get(url, params=params)

        hits = response.json().get("result", {}).get("hits", {}).get("hit", [])
        papers = []

        for hit in hits:
            paper = parse_dblp_hit(hit, raw_query=query)
            if paper is not None:
                papers.append(paper)

        return papers
