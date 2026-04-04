# scrapers/scholar_commons.py

import requests
from bs4 import BeautifulSoup
import time

from scrapers.base import BaseScraper
from models.paper import Paper


class ScholarCommonsScraper(BaseScraper):
    def __init__(self):
        # Example: University of South Carolina
        self.base_url = "https://scholarcommons.sc.edu/do/search/"
        self.headers = {
            "User-Agent": "Mozilla/5.0"
        }

    def search(self, query):
        html = self._fetch(query)
        papers = self._parse(html)

        # polite delay
        time.sleep(1)

        return papers

    def _fetch(self, query):
        params = {
            "q": query
        }

        response = requests.get(
            self.base_url,
            params=params,
            headers=self.headers,
            timeout=10
        )

        if response.status_code != 200:
            print(f"[ScholarCommons] Error: {response.status_code}")
            return ""

        return response.text

    def _parse(self, html):
        soup = BeautifulSoup(html, "html.parser")
        papers = []

        results = soup.select(".search-result")

        for item in results:
            try:
                # Title + URL
                title_tag = item.select_one(".title a")
                title = title_tag.text.strip() if title_tag else ""
                url = title_tag["href"] if title_tag else ""

                if url and not url.startswith("http"):
                    url = "https://scholarcommons.sc.edu" + url

                # Authors
                authors_tag = item.select_one(".author")
                authors = []

                if authors_tag:
                    authors = [
                        a.strip()
                        for a in authors_tag.text.split(",")
                    ]

                # Abstract (often not present in search page)
                abstract = ""

                if not title:
                    continue

                papers.append(
                    Paper(
                        title=title,
                        authors=authors,
                        abstract=abstract,
                        source="scholar_commons",
                        url=url
                    )
                )

            except Exception:
                continue

        print(f"[ScholarCommons] Extracted {len(papers)} papers")

        return papers