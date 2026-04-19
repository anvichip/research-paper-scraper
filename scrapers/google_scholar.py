# # scrapers/google_scholar.py

# import time
# import random
# import requests
# from bs4 import BeautifulSoup

# from scrapers.base import BaseScraper
# from models.paper import Paper

# class GoogleScholarScraper(BaseScraper):
#     def __init__(self):
#         self.base_url = "https://scholar.google.com/scholar"
#         url = f"https://scholar.google.com/scholar?start={page*10}&q={query}&hl=en&as_sdt=0,5"

#         self.headers = {
#             "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
#                           "AppleWebKit/537.36 (KHTML, like Gecko) "
#                           "Chrome/120.0 Safari/537.36"
#         }

#     def search(self, query):
#         html = self._fetch(query)
#         papers = self._parse(html)

#         # Avoid rate limits
#         time.sleep(random.uniform(2, 5))

#         return papers

#     def _fetch(self, query):
#         params = {
#             "q": query,
#             "hl": "en"
#         }

#         response = requests.get(
#             self.base_url,
#             params=params,
#             headers=self.headers,
#             timeout=10
#         )

#         if response.status_code != 200:
#             print(f"[Google Scholar] error: {response.status_code}")
#             return ""
#         else:
#             print(f"[Google Scholar] fetched successfully for query: {query}")

#         return response.text

#     def _parse(self, html):
#         soup = BeautifulSoup(html, "html.parser")
#         papers = []

#         results = soup.select(".gs_ri")
#         print(f"[Google Scholar] found {len(results)} results")

#         for item in results:
#             try:
#                 # Title + URL
#                 title_tag = item.select_one(".gs_rt")
#                 link_tag = title_tag.find("a") if title_tag else None

#                 title = title_tag.text if title_tag else ""
#                 url = link_tag["href"] if link_tag else ""

#                 # Abstract
#                 abstract_tag = item.select_one(".gs_rs")
#                 abstract = abstract_tag.text if abstract_tag else ""

#                 # Authors + year (in one line)
#                 meta_tag = item.select_one(".gs_a")
#                 authors = []

#                 if meta_tag:
#                     meta_text = meta_tag.text
#                     authors_part = meta_text.split("-")[0]
#                     authors = [a.strip() for a in authors_part.split(",")]

#                 papers.append(
#                     Paper(
#                         title=title.strip(),
#                         authors=authors,
#                         abstract=abstract.strip(),
#                         source="google_scholar",
#                         url=url
#                     )
#                 )

#             except Exception:
#                 continue

#         return papers

import time
import random
import requests
from bs4 import BeautifulSoup
import re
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

    def search(self, query, num_pages=5):
        all_papers = []

        for page in range(num_pages):
            html = self._fetch(query, start=page * 10)
            papers = self._parse(html)
            all_papers.extend(papers)

            # Avoid rate limits
            time.sleep(random.uniform(2, 5))

        print(f"[Google Scholar] total papers fetched: {len(all_papers)}")
        return all_papers

    def _fetch(self, query, start=0):
        params = {
            "q": query,
            "hl": "en",
            "start": start,
            "as_sdt": "0,5"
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
            print(f"[Google Scholar] fetched page (start={start})")

        return response.text

    def _parse(self, html):
        soup = BeautifulSoup(html, "html.parser")
        papers = []

        results = soup.find_all("div", class_="gs_ri")
        print(f"[Google Scholar] found {len(results)} results")

        for result in results:
            try:
                # Title + URL
                title_tag = result.find("h3", class_="gs_rt")
                link_tag = title_tag.find("a") if title_tag else None

                title = title_tag.text.strip() if title_tag else ""
                url = link_tag["href"] if link_tag else ""

                # Abstract
                abstract_tag = result.find("div", class_="gs_rs")
                abstract = abstract_tag.text.strip() if abstract_tag else ""

                # Authors
                meta_tag = result.find("div", class_="gs_a")
                authors = []

                if meta_tag:
                    authors_part = meta_tag.text.split("-")[0]
                    authors = [a.strip() for a in authors_part.split(",")]
                    meta_text = meta_tag.text
                
                year_match = re.search(r"\b(19|20)\d{2}\b", meta_text)
                if year_match:
                    year = int(year_match.group())

                papers.append(
                    Paper(
                        title=title,
                        authors=authors,
                        abstract=abstract,
                        source="google_scholar",
                        url=url,
                        year=year if year_match else None
                    )
                )

            except Exception:
                continue

        return papers