from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import time

from scrapers.base import BaseScraper
from models.paper import Paper


class ConnectedPapersScraper(BaseScraper):
    def __init__(self):
        self.base_url = "https://www.connectedpapers.com/search?q="

        # Allowed academic domains
        self.allowed_domains = [
            "arxiv.org",
            "semanticscholar.org",
            "doi.org",
            "ieee.org",
            "acm.org",
            "springer.com"
        ]

    def search(self, query):
        html = self._fetch(query)
        return self._parse(html)

    def _fetch(self, query):
        url = f"{self.base_url}{query}"

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            print(f"[ConnectedPapers] Fetching: {url}")

            page.goto(url, timeout=60000)

            # wait for JS content to load
            page.wait_for_timeout(5000)

            content = page.content()

            browser.close()

        return content

    def _parse(self, html):
        soup = BeautifulSoup(html, "html.parser")
        papers = []
        seen_urls = set()

        for link in soup.find_all("a", href=True):
            try:
                url = link["href"]
                title = link.text.strip()

                # ❌ Skip empty or short titles
                if not title or len(title) < 20:
                    continue

                # ❌ Skip internal links
                if not url.startswith("http"):
                    continue

                # ❌ Skip non-academic links
                if not any(domain in url for domain in self.allowed_domains):
                    continue

                # ❌ Remove duplicates
                if url in seen_urls:
                    continue

                seen_urls.add(url)

                papers.append(
                    Paper(
                        title=title,
                        authors=[],
                        abstract="",
                        source="connected_papers",
                        url=url
                    )
                )

            except Exception:
                continue

        print(f"[ConnectedPapers] Extracted {len(papers)} papers")

        return papers[:10]  # limit results