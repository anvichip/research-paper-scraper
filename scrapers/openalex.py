from models.paper import Paper
from scrapers.base import BaseScraper
from utils.http import APIClient
from utils.query_builders import build_openalex_queries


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


class OpenAlexScraper(BaseScraper):
    name = "openalex"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = APIClient()
        self.base_url = "https://api.openalex.org/works"

    def build_queries(self, profile):
        return build_openalex_queries(profile)

    def search_query(self, query, profile, options=None):
        params = {
            "search": query,
            "filter": (
                f"from_publication_date:{profile.year_min}-01-01,"
                "language:en,"
                "is_retracted:false"
            ),
            "per-page": 25,
            "api_key": self.api_key,
        }
        response = self.client.get_json(self.base_url, params=params)
        papers = []

        for result in response.get("results", []):
            authors = []
            for authorship in result.get("authorships", []):
                author = authorship.get("author", {})
                name = author.get("display_name")
                if name:
                    authors.append(name)

            venue = (
                result.get("primary_location", {})
                .get("source", {})
                .get("display_name")
            )

            papers.append(
                Paper(
                    title=result.get("display_name", ""),
                    authors=authors,
                    abstract=reconstruct_abstract(result.get("abstract_inverted_index")),
                    source=self.name,
                    url=(
                        result.get("primary_location", {}).get("landing_page_url")
                        or result.get("id", "")
                    ),
                    year=result.get("publication_year"),
                    doi=result.get("doi"),
                    venue=venue,
                    citation_count=result.get("cited_by_count"),
                    raw_query=query,
                )
            )

        return papers
