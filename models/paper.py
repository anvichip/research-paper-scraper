# models/paper.py

class Paper:
    def __init__(self, title, authors, abstract, source, url, year):
        self.title = title
        self.authors = authors
        self.abstract = abstract
        self.source = source
        self.url = url
        self.year = year

    def to_dict(self):
        return {
            "title": self.title,
            "authors": ", ".join(self.authors) if isinstance(self.authors, list) else self.authors,
            "abstract": self.abstract,
            "source": self.source,
            "url": self.url,
            "year": self.year
        }