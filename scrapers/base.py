from abc import ABC, abstractmethod


class BaseScraper(ABC):
    name = "base"

    def search(self, profile, options=None):
        papers = []
        options = options or {}

        for query in self.build_queries(profile):
            try:
                papers.extend(self.search_query(query, profile, options=options))
            except Exception as exc:
                print(f"[{self.name}] query failed for '{query}': {exc}")

        return papers

    @abstractmethod
    def build_queries(self, profile):
        raise NotImplementedError

    @abstractmethod
    def search_query(self, query, profile, options=None):
        raise NotImplementedError
