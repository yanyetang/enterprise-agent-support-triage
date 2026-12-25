"""Browse and read the corpus: the table of contents behind Claude's tools.

Every method returns a plain dict. On failure the dict has an "error" key with a
message Claude can act on, so a bad request never stops the run.
"""

from collections import Counter

from agent.corpus import Article
from agent.schema import product_areas


class Corpus:
    """Built once from the loaded articles; answers browse and read requests."""

    def __init__(self, articles: list[Article]):
        self._articles = articles
        self._path_to_article = {article.path: article for article in articles}
        self.companies = sorted({article.company for article in articles})
        self.product_areas = product_areas(articles)

    def list_sections(self, company: str) -> dict:
        """A company's sections, each with how many articles it holds."""
        if company not in self.companies:
            valid = ", ".join(repr(c) for c in self.companies)
            return {"error": f"No company {company!r}. Choose one of {valid}."}
        counts = Counter(
            article.section for article in self._articles if article.company == company
        )
        return {"sections": dict(sorted(counts.items()))}

    def list_articles(self, company: str, section: str) -> dict:
        """The titles and paths of the articles in one section, in corpus order."""
        listing = self.list_sections(company)
        if "error" in listing:
            return listing
        sections = listing["sections"]
        if section not in sections:
            valid = ", ".join(repr(s) for s in sections)
            return {
                "error": f"No section {section!r} for {company!r}. Choose one of {valid}."
            }
        articles = {
            article.path: article.title
            for article in self._articles
            if article.company == company and article.section == section
        }
        return {"articles": articles}

    def read_article(self, path: str) -> dict:
        """One article's title and full text, by its path."""
        article = self._path_to_article.get(path)
        if article is None:
            return {
                "error": f"No article at {path!r}. Use search_corpus or "
                "list_articles to find a valid path."
            }
        return {"title": article.title, "body": article.body}
