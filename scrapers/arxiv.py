import time

from models.paper import Paper
from scrapers.base import BaseScraper
from utils.query_builders import build_arxiv_queries


class ArxivScraper(BaseScraper):
    name = "arxiv"

    def __init__(self, max_results=75):
        self.max_results = max_results

        try:
            import arxiv as arxiv_lib
        except ImportError:
            arxiv_lib = None

        self.arxiv = arxiv_lib
        self.client = None

        if self.arxiv is not None:
            self.client = self.arxiv.Client(
                page_size=50,
                delay_seconds=3.0,
                num_retries=3,
            )

    def build_queries(self, profile):
        return build_arxiv_queries(profile)

    def search_query(self, query, profile, options=None):
        if self.client is None or self.arxiv is None:
            raise RuntimeError("arxiv package is not installed")

        search = self.arxiv.Search(
            query=query,
            max_results=self.max_results,
            sort_by=self.arxiv.SortCriterion.Relevance,
        )

        papers = []

        for result in self.client.results(search):
            papers.append(
                Paper(
                    title=result.title,
                    authors=[author.name for author in result.authors],
                    abstract=result.summary.replace("\n", " "),
                    source=self.name,
                    url=result.entry_id,
                    year=result.published.year,
                    doi=result.doi,
                    venue=result.journal_ref,
                    raw_query=query,
                )
            )

        time.sleep(1)
        return papers
