"""Load the support corpus: one Article per Markdown file, read from its frontmatter."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Article:
    path: str      # relative to the data directory, e.g. "hackerrank/screen/test-settings/123-email.md"
    company: str   # top-level folder: "hackerrank", "claude" or "visa"
    title: str     # frontmatter `title`
    section: str   # first two breadcrumbs joined with " / "
    body: str      # the Markdown text after the frontmatter


def load_corpus(data_dir: Path) -> list[Article]:
    """Read every article under data_dir and return them as Article objects."""
    raise NotImplementedError
