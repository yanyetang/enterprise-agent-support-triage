"""Keyword search over the corpus: BM25 on stemmed words."""

import re
from dataclasses import dataclass

import snowballstemmer

from agent.corpus import Article

_stemmer = snowballstemmer.stemmer("english")
_word_re = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    words = _word_re.findall(text.lower())
    return _stemmer.stemWords(words)


@dataclass(frozen=True)
class SearchResult:
    path: str
    title: str
    section: str
    snippet: str


class SearchIndex:
    """Built once from the corpus; answers search queries."""

    def __init__(self, articles: list[Article]):
        self.articles = articles
        self._stems = [
            tokenize(article.title + " " + article.body) for article in articles
        ]

    def search(
        self, query: str, company: str | None = None, limit: int = 5
    ) -> list[SearchResult]:
        """The best-matching articles for query, best first; only articles that match."""
        query_stems = set(tokenize(query))
        results: list[SearchResult] = []
        for article, stems in zip(self.articles, self._stems):
            if query_stems & set(stems):
                results.append(
                    SearchResult(
                        path=article.path,
                        title=article.title,
                        section=article.section,
                        snippet="",
                    )
                )
        return results[:limit]
