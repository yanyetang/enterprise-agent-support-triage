"""Keyword search over the corpus: BM25 on stemmed words."""

from dataclasses import dataclass

from agent.corpus import Article


@dataclass(frozen=True)
class SearchResult:
    path: str
    title: str
    section: str
    snippet: str


class SearchIndex:
    """Built once from the corpus; answers search queries."""

    def __init__(self, articles: list[Article]):
        pass

    def search(self, query: str, company: str | None = None, limit: int = 5) -> list[SearchResult]:
        """The best-matching articles for query, best first; only articles that match."""
        return []
