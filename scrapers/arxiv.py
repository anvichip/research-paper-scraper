import arxiv
import time
from models.paper import Paper
from scrapers.base import BaseScraper


class ArxivScraper(BaseScraper):
    def __init__(self):
        self.client = arxiv.Client()

    def search(self, query):
        retries = 3

        for attempt in range(retries):
            try:
                search = arxiv.Search(
                    query=query,
                    max_results=200,
                    sort_by=arxiv.SortCriterion.SubmittedDate
                )
                total_results = len(list(self.client.results(search)))
                print(f"[arxiv] total results for '{query}': {total_results}")

                papers = []

                for result in self.client.results(search):
                    print(result)
                    papers.append(
                        Paper(
                            title=result.title,
                            authors=[a.name for a in result.authors],
                            abstract=result.summary.replace("\n", " "),
                            source="arxiv",
                            url=result.entry_id,
                            year=result.published.year
                        )
                    )

                time.sleep(3)  # rate limit protection
                return papers

            except Exception as e:
                print(f"[arxiv] retry {attempt+1}] {e}")
                time.sleep(5 * (attempt + 1))  # exponential backoff

        return []