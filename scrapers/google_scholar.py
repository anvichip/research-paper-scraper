import random
import re
import time

import requests

from models.paper import Paper
from scrapers.base import BaseScraper
from utils.query_builders import build_noisy_queries


class GoogleScholarScraper(BaseScraper):
    name = "google_scholar"

    def __init__(self):
        self.base_url = "https://scholar.google.com/scholar"
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            )
        }

    def build_queries(self, profile):
        return build_noisy_queries(profile)

    def search_query(self, query, profile, options=None):
        all_papers = []
        num_pages = (options or {}).get("google_scholar_pages", 2)

        for page in range(num_pages):
            html = self._fetch(query, start=page * 10)
            if not html:
                break

            papers = self._parse(html, query)
            all_papers.extend(papers)
            time.sleep(random.uniform(2, 4))

        return all_papers

    def _fetch(self, query, start=0):
        params = {
            "q": query,
            "hl": "en",
            "start": start,
            "as_sdt": "0,5",
        }
        response = requests.get(
            self.base_url,
            params=params,
            headers=self.headers,
            timeout=10,
        )

        if response.status_code != 200:
            print(f"[Google Scholar] error: {response.status_code}")
            return ""

        return response.text

    def _parse(self, html, raw_query):
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        papers = []

        for result in soup.find_all("div", class_="gs_ri"):
            title_tag = result.find("h3", class_="gs_rt")
            link_tag = title_tag.find("a") if title_tag else None
            abstract_tag = result.find("div", class_="gs_rs")
            meta_tag = result.find("div", class_="gs_a")

            title = title_tag.get_text(" ", strip=True) if title_tag else ""
            if not title:
                continue

            meta_text = meta_tag.get_text(" ", strip=True) if meta_tag else ""
            authors = []

            if meta_text:
                authors_part = meta_text.split("-")[0]
                authors = [author.strip() for author in authors_part.split(",") if author.strip()]

            year_match = re.search(r"\b(19|20)\d{2}\b", meta_text)
            year = int(year_match.group()) if year_match else None

            papers.append(
                Paper(
                    title=title,
                    authors=authors,
                    abstract=abstract_tag.get_text(" ", strip=True) if abstract_tag else "",
                    source=self.name,
                    url=link_tag["href"] if link_tag else "",
                    year=year,
                    raw_query=raw_query,
                )
            )

        return papers
