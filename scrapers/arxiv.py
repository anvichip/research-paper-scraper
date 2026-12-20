import arxiv
import requests

from models.paper import Paper
from scrapers.base import BaseScraper


class _TimeoutSession(requests.Session):
    def __init__(self, timeout):
        super().__init__()
        self.timeout = timeout

    def request(self, method, url, **kwargs):
        kwargs.setdefault("timeout", self.timeout)
        return super().request(method, url, **kwargs)


class ArxivScraper(BaseScraper):
    def __init__(self, *, limit=200, timeout=30):
        self.client = arxiv.Client(page_size=min(limit, 100), delay_seconds=5)
        # arxiv.Client does not expose a timeout setting for its HTTP session.
        self.client._session = _TimeoutSession(timeout)
        self.limit = limit

    def search(self, query):
        search = arxiv.Search(
            query=query,
            max_results=self.limit,
            sort_by=arxiv.SortCriterion.SubmittedDate,
        )
        return [
            Paper(
                title=result.title,
                authors=[author.name for author in result.authors],
                abstract=result.summary.replace("\n", " "),
                source="arxiv",
                url=result.entry_id,
                year=result.published.year,
            )
            for result in self.client.results(search)
        ]
