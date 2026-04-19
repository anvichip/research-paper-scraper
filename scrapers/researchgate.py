# scrapers/researchgate.py

import requests
import time
import re

from scrapers.base import BaseScraper
from models.paper import Paper


class ResearchGateScraper(BaseScraper):
    def __init__(self):
        self.base_url = "https://www.researchgate.net/search.SearchBox.loadMore.html"

        # realistic headers
        self.headers = {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0 Safari/537.36",
            "Referer": "https://www.researchgate.net/search",
            "X-Requested-With": "XMLHttpRequest",
            "Accept-Language": "en-US,en;q=0.9",
            "Connection": "keep-alive",
        }

        # persistent session (important)
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        # regex for year validation
        self.pub_year_regex = r'^[a-zA-Z]{3}\s20\d{2}$'

    # ---------------------------
    # PUBLIC METHOD
    # ---------------------------
    def search(self, query):
        self._warmup()

        offset = 0
        limit = 25
        papers = []

        max_pages = 3  # prevent aggressive scraping
        page = 0

        while page < max_pages:
            data = self._fetch_with_retry(query, offset, limit)

            if not data:
                break

            publication = data.get("result", {}).get("searchSearch", {}).get("publication", {})
            items = publication.get("items", [])

            for item in items:
                paper = self._parse_item(item)
                if paper:
                    papers.append(paper)

            offset = publication.get("nextOffset", 0)

            if offset == 0:
                break

            page += 1
            time.sleep(3)  # rate limit

        print(f"[ResearchGate] Extracted {len(papers)} papers")
        return papers

    # ---------------------------
    # SESSION WARMUP
    # ---------------------------
    def _warmup(self):
        try:
            print("[ResearchGate] Warming up session...")
            self.session.get("https://www.researchgate.net/", timeout=10)
            time.sleep(2)
        except:
            pass

    # ---------------------------
    # FETCH WITH RETRY
    # ---------------------------
    def _fetch_with_retry(self, query, offset, limit):
        retries = 3

        for attempt in range(retries):
            data = self._fetch(query, offset, limit)

            if data:
                return data

            print(f"[ResearchGate] Retry {attempt+1}...")
            time.sleep(5 * (attempt + 1))

        return None

    # ---------------------------
    # FETCH
    # ---------------------------
    def _fetch(self, query, offset, limit):
        params = {
            "query": query,
            "type": "publication",
            "subfilter[publicationType]": "article",
            "offset": offset,
            "limit": limit,
        }

        try:
            response = self.session.get(
                self.base_url,
                params=params,
                timeout=10
            )

            if response.status_code == 403:
                print("[ResearchGate] 403 blocked")
                return None

            if response.status_code != 200:
                print(f"[ResearchGate] Status: {response.status_code}")
                return None

            try:
                return response.json()
            except Exception:
                print("[ResearchGate] Non-JSON response (blocked)")
                return None

        except Exception as e:
            print(f"[ResearchGate] Fetch error: {e}")
            return None

    # ---------------------------
    # PARSER
    # ---------------------------
    def _parse_item(self, item):
        try:
            # Title
            title = item.get("title", "").strip()
            if not title:
                return None

            # Authors
            authors = [
                a.get("name")
                for a in item.get("authors", [])
                if "name" in a
            ]

            # Abstract
            abstract = item.get("abstract", "")

            # Year filtering
            meta = item.get("metaItems", [])
            if not meta:
                return None

            announced = meta[0].get("label", "")

            year = None
            year_match = re.search(r"\b(19|20)\d{2}\b", announced)
            if year_match:
                year = int(year_match.group())
            else:
                return None  # skip if no valid year

            if not re.search(self.pub_year_regex, announced):
                return None

            # URL
            url = item.get("urls", {}).get("bareRootUrl", "")

            return Paper(
                title=title,
                authors=authors,
                abstract=abstract,
                source="researchgate",
                url=url,
                year=year
            )

        except Exception:
            return None