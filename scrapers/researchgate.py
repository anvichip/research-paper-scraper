import re
import time

import requests

from models.paper import Paper
from scrapers.base import BaseScraper
from utils.query_builders import build_noisy_queries


class ResearchGateScraper(BaseScraper):
    name = "researchgate"

    def __init__(self):
        self.base_url = "https://www.researchgate.net/search.SearchBox.loadMore.html"
        self.headers = {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0 Safari/537.36"
            ),
            "Referer": "https://www.researchgate.net/search",
            "X-Requested-With": "XMLHttpRequest",
            "Accept-Language": "en-US,en;q=0.9",
            "Connection": "keep-alive",
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def build_queries(self, profile):
        return build_noisy_queries(profile)

    def search_query(self, query, profile, options=None):
        self._warmup()

        offset = 0
        limit = 25
        max_pages = (options or {}).get("researchgate_pages", 1)
        page = 0
        papers = []

        while page < max_pages:
            data = self._fetch_with_retry(query, offset, limit)
            if not data:
                break

            publication = data.get("result", {}).get("searchSearch", {}).get("publication", {})
            items = publication.get("items", [])

            for item in items:
                paper = self._parse_item(item, query)
                if paper is not None:
                    papers.append(paper)

            offset = publication.get("nextOffset", 0)
            if not offset:
                break

            page += 1
            time.sleep(2)

        return papers

    def _warmup(self):
        try:
            self.session.get("https://www.researchgate.net/", timeout=10)
            time.sleep(1)
        except requests.RequestException:
            return

    def _fetch_with_retry(self, query, offset, limit):
        retries = 3

        for attempt in range(retries):
            data = self._fetch(query, offset, limit)
            if data:
                return data

            time.sleep(2 * (attempt + 1))

        return None

    def _fetch(self, query, offset, limit):
        params = {
            "query": query,
            "type": "publication",
            "subfilter[publicationType]": "article",
            "offset": offset,
            "limit": limit,
        }

        try:
            response = self.session.get(self.base_url, params=params, timeout=10)
        except requests.RequestException as exc:
            print(f"[ResearchGate] Fetch error: {exc}")
            return None

        if response.status_code == 403:
            print("[ResearchGate] 403 blocked")
            return None

        if response.status_code != 200:
            print(f"[ResearchGate] Status: {response.status_code}")
            return None

        try:
            return response.json()
        except ValueError:
            print("[ResearchGate] Non-JSON response")
            return None

    def _parse_item(self, item, raw_query):
        title = item.get("title", "").strip()
        if not title:
            return None

        authors = [
            author.get("name", "").strip()
            for author in item.get("authors", [])
            if author.get("name")
        ]

        meta_labels = [
            meta.get("label", "")
            for meta in item.get("metaItems", [])
            if meta.get("label")
        ]
        meta_text = " ".join(meta_labels)

        year_match = re.search(r"\b(19|20)\d{2}\b", meta_text)
        year = int(year_match.group()) if year_match else None

        return Paper(
            title=title,
            authors=authors,
            abstract=item.get("abstract", "") or "",
            source=self.name,
            url=item.get("urls", {}).get("bareRootUrl", ""),
            year=year,
            raw_query=raw_query,
        )
