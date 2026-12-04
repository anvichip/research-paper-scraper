import arxiv

from models.paper import Paper
from scrapers.base import BaseScraper


class ArxivScraper(BaseScraper):
    def __init__(self):
        self.client = arxiv.Client()

    def search(self, query):
        search = arxiv.Search(
            query=query,
            max_results=200,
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
