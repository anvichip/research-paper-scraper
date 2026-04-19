# scrapers/dblp.py
from utils.http import APIClient
from scrapers.base import BaseScraper
from models.paper import Paper


def parse_dblp_hit(hit: dict) -> Paper:
    try:
        info = hit.get("info", {})

        # Title
        title = info.get("title", "").strip()

        # Authors (handle multiple formats)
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

        # URL (prefer DOI / ee if available)
        url = (
            info.get("ee")
            or info.get("url")
            or ""
        )

        # Abstract (DBLP usually doesn’t provide)
        abstract = ""

        year = info.get("year")
        if year:
            year = int(year)
        else:
            year = None

        return Paper(
            title=title,
            authors=authors,
            abstract=abstract,
            source="dblp",
            url=url,
            year=year
        )

    except Exception as e:
        print(f"DBLP parse error: {e}")
        return None

class DBLPScraper(BaseScraper):
    def __init__(self):
        self.client = APIClient()
    
    def _parse(self, data):
        papers = []

        hits = data.get("result", {}).get("hits", {}).get("hit", [])

        for hit in hits:
            paper = parse_dblp_hit(hit)
            if paper:
                papers.append(paper)

        return papers

    def search(self, query):
        url = "https://dblp.org/search/publ/api"
        params = {"q": query, "format": "json", "h": 100}
        
        response = self.client.get(url, params=params)
        print(f"[DBLP] API response status: {response.status_code}")
        papers = self._parse(response.json())
        print(f"[DBLP] parsed {len(papers)} papers for query: {query}")
        return papers