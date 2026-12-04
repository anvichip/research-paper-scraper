# models/paper.py

class Paper:
    def __init__(self, title, authors, abstract, source, url, year, *, doi="",
                 publication_date=None, venue="", openalex_id="", open_access_url=None):
        self.title = title
        self.authors = authors
        self.abstract = abstract
        self.source = source
        self.url = url
        self.year = year
        self.doi = doi
        self.publication_date = publication_date
        self.venue = venue
        self.openalex_id = openalex_id
        self.open_access_url = open_access_url

    def to_dict(self):
        return {
            "title": self.title,
            "authors": ", ".join(self.authors) if isinstance(self.authors, list) else self.authors,
            "abstract": self.abstract,
            "source": self.source,
            "url": self.url,
            "year": self.year,
            "doi": self.doi,
            "publication_date": self.publication_date,
            "venue": self.venue,
            "openalex_id": self.openalex_id,
            "open_access_url": self.open_access_url,
        }