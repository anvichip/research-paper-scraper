# scrapers/google_scholar.py

import time
import random
import requests
from bs4 import BeautifulSoup

from scrapers.base import BaseScraper
from models.paper import Paper


class GoogleScholarScraper(BaseScraper):
    def __init__(self):
        self.base_url = "https://scholar.google.com/scholar"

        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0 Safari/537.36"
        }

    def search(self, query):
        html = self._fetch(query)
        papers = self._parse(html)

        # Avoid rate limits
        time.sleep(random.uniform(2, 5))

        return papers

    def _fetch(self, query):
        params = {
            "q": query,
            "hl": "en"
        }

        response = requests.get(
            self.base_url,
            params=params,
            headers=self.headers,
            timeout=10
        )

        if response.status_code != 200:
            print(f"[Google Scholar] error: {response.status_code}")
            return ""
        else:
            print(f"[Google Scholar] fetched successfully for query: {query}")

        return response.text

    def _parse(self, html):
        soup = BeautifulSoup(html, "html.parser")
        papers = []

        results = soup.select(".gs_ri")
        print(f"[Google Scholar] found {len(results)} results")

        for item in results:
            try:
                # Title + URL
                title_tag = item.select_one(".gs_rt")
                link_tag = title_tag.find("a") if title_tag else None

                title = title_tag.text if title_tag else ""
                url = link_tag["href"] if link_tag else ""

                # Abstract
                abstract_tag = item.select_one(".gs_rs")
                abstract = abstract_tag.text if abstract_tag else ""

                # Authors + year (in one line)
                meta_tag = item.select_one(".gs_a")
                authors = []

                if meta_tag:
                    meta_text = meta_tag.text
                    authors_part = meta_text.split("-")[0]
                    authors = [a.strip() for a in authors_part.split(",")]

                papers.append(
                    Paper(
                        title=title.strip(),
                        authors=authors,
                        abstract=abstract.strip(),
                        source="google_scholar",
                        url=url
                    )
                )

            except Exception:
                continue

        return papers