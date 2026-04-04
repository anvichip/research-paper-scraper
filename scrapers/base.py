from abc import ABC, abstractmethod

class BaseScraper(ABC):
    @abstractmethod
    def search(self, query: str):
        pass