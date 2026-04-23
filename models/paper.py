from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar


def _unique_ordered(values: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []

    for value in values:
        cleaned = value.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            output.append(cleaned)

    return output


def _combine_multi_values(left: str | None, right: str | None) -> str | None:
    merged = _unique_ordered(
        [part for part in ((left or "").split("|") + (right or "").split("|")) if part]
    )
    return "|".join(merged) if merged else None


@dataclass
class Paper:
    CSV_FIELDS: ClassVar[list[str]] = [
        "title",
        "authors",
        "abstract",
        "source",
        "url",
        "year",
        "doi",
        "venue",
        "citation_count",
        "match_score",
        "match_reasons",
        "rejection_reason",
        "raw_query",
        "review_model",
        "review_decision",
        "review_reason",
    ]

    title: str
    authors: list[str] | str | None = field(default_factory=list)
    abstract: str = ""
    source: str = ""
    url: str = ""
    year: int | None = None
    doi: str | None = None
    venue: str | None = None
    citation_count: int | None = None
    match_score: int | None = None
    match_reasons: list[str] = field(default_factory=list)
    rejection_reason: str | None = None
    raw_query: str | None = None
    review_model: str | None = None
    review_decision: str | None = None
    review_reason: str | None = None

    def __post_init__(self) -> None:
        if self.authors is None:
            self.authors = []
        elif isinstance(self.authors, str):
            self.authors = _unique_ordered(
                [author.strip() for author in self.authors.split(",")]
            )
        else:
            self.authors = _unique_ordered(list(self.authors))

        self.title = (self.title or "").strip()
        self.abstract = (self.abstract or "").strip()
        self.source = (self.source or "").strip()
        self.url = (self.url or "").strip()
        self.doi = (self.doi or "").strip() or None
        self.venue = (self.venue or "").strip() or None
        self.raw_query = (self.raw_query or "").strip() or None
        self.review_model = (self.review_model or "").strip() or None
        self.review_decision = (self.review_decision or "").strip() or None
        self.review_reason = (self.review_reason or "").strip() or None
        self.match_reasons = _unique_ordered(self.match_reasons)

    @classmethod
    def csv_headers(cls) -> list[str]:
        return list(cls.CSV_FIELDS)

    def metadata_quality(self) -> int:
        score = 0
        score += min(len(self.abstract), 400)
        score += 50 if self.doi else 0
        score += 20 if self.venue else 0
        score += 10 if self.year else 0
        score += 10 if self.citation_count is not None else 0
        score += len(self.authors)
        return score

    def merge_from(self, other: "Paper") -> None:
        self.authors = _unique_ordered(self.authors + other.authors)

        if other.abstract and len(other.abstract) > len(self.abstract):
            self.abstract = other.abstract

        if other.url and not self.url:
            self.url = other.url

        if other.year is not None and self.year is None:
            self.year = other.year

        if other.doi and not self.doi:
            self.doi = other.doi

        if other.venue and not self.venue:
            self.venue = other.venue

        if other.citation_count is not None:
            if self.citation_count is None or other.citation_count > self.citation_count:
                self.citation_count = other.citation_count

        self.source = _combine_multi_values(self.source, other.source) or self.source
        self.raw_query = (
            _combine_multi_values(self.raw_query, other.raw_query) or self.raw_query
        )

        if other.review_model and not self.review_model:
            self.review_model = other.review_model

        if other.review_decision and not self.review_decision:
            self.review_decision = other.review_decision

        if other.review_reason and not self.review_reason:
            self.review_reason = other.review_reason

    def to_dict(self) -> dict[str, object]:
        return {
            "title": self.title,
            "authors": ", ".join(self.authors),
            "abstract": self.abstract,
            "source": self.source,
            "url": self.url,
            "year": self.year,
            "doi": self.doi,
            "venue": self.venue,
            "citation_count": self.citation_count,
            "match_score": self.match_score,
            "match_reasons": "; ".join(self.match_reasons),
            "rejection_reason": self.rejection_reason,
            "raw_query": self.raw_query,
            "review_model": self.review_model,
            "review_decision": self.review_decision,
            "review_reason": self.review_reason,
        }
