"""Keyword search over the corpus: BM25 on stemmed words."""

import functools
import math
import re
from collections import Counter
from dataclasses import dataclass

import snowballstemmer

from agent.corpus import Article

_STEMMER = snowballstemmer.stemmer("english")
_WORD_RE = re.compile(r"[a-z0-9]+")
K1 = 1.5
B = 0.75
_NOT_ORDINARY = ("#", "_Last updated", "![")  # headings, last updated line, images
_SNIPPET_CHARS = 200


@functools.cache
def _stem(word: str) -> str:
    """One word's stem, remembered after the first time."""
    return _STEMMER.stemWord(word)


def tokenize(text: str) -> list[str]:
    """Lowercase text, split it into runs of letters and digits, and stem each word."""
    words = _WORD_RE.findall(text.lower())
    return [_stem(word) for word in words]


def _indexed_text(article: Article) -> str:
    """The text BM25 indexes: title and section twice, so matches there count extra."""
    return f"{article.title} {article.title} {article.section} {article.section} {article.body}"


def _snippet(article: Article, query_stems: set[str]) -> str:
    """The first ordinary line with a query word (by stem), else the first ordinary line;
    cut to 200 characters."""
    first_ordinary_line = ""
    for line in article.body.splitlines():
        line = line.strip()
        if line.startswith(_NOT_ORDINARY):
            continue
        if not first_ordinary_line:
            first_ordinary_line = line
        stems = set(tokenize(line))
        if stems & query_stems:
            return line[:_SNIPPET_CHARS]
    return first_ordinary_line[:_SNIPPET_CHARS]


@dataclass(frozen=True)
class SearchResult:
    path: str
    title: str
    section: str
    snippet: str


class SearchIndex:
    """Built once from the corpus; answers search queries."""

    def __init__(self, articles: list[Article]):
        self._articles = articles
        stems_per_article = [tokenize(_indexed_text(article)) for article in articles]
        self._counts = [Counter(stems) for stems in stems_per_article]
        self._lengths = [len(stems) for stems in stems_per_article]
        self._avg_length = sum(self._lengths) / len(self._lengths) if self._lengths else 0
        self._doc_freqs: Counter[str] = Counter()
        for counts in self._counts:
            self._doc_freqs.update(counts.keys())

    def _score(self, query_stems: set[str], counts: Counter[str], length: int) -> float:
        article_count = len(self._articles)
        score = 0.0
        for stem in query_stems:
            if stem in counts:
                tf = counts[stem]
                df = self._doc_freqs[stem]
                idf = math.log((article_count - df + 0.5) / (df + 0.5) + 1)
                score += idf * (tf * (K1 + 1)) / (tf + K1 * (1 - B + B * length / self._avg_length))
        return score

    def search_with_scores(
        self, query: str, company: str | None = None, limit: int = 5
    ) -> list[tuple[float, SearchResult]]:
        """The same results as search, each paired with its BM25 score, best first."""
        query_stems = set(tokenize(query))
        ranked = []
        for article, counts, length in zip(self._articles, self._counts, self._lengths):
            if company is not None and article.company != company:
                continue
            score = self._score(query_stems, counts, length)
            if score > 0:
                ranked.append((score, article))
        # sort is stable: tied articles keep corpus order, so results repeat exactly
        ranked.sort(key=lambda pair: pair[0], reverse=True)

        return [
            (
                score,
                SearchResult(
                    path=article.path,
                    title=article.title,
                    section=article.section,
                    snippet=_snippet(article, query_stems),
                ),
            )
            for score, article in ranked[:limit]
        ]

    def search(self, query: str, company: str | None = None, limit: int = 5) -> list[SearchResult]:
        """The best-matching articles for query, best first; only articles that match."""
        return [result for _, result in self.search_with_scores(query, company, limit)]
