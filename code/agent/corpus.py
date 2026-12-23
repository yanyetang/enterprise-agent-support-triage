"""Load the support corpus: one Article per Markdown file, read from its frontmatter."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Article:
    path: str  # relative to the data directory, e.g. "hackerrank/screen/test-settings/123-email.md"
    company: str  # top-level folder: "hackerrank", "claude" or "visa"
    title: str  # frontmatter `title`
    section: str  # first two breadcrumbs joined with " / "
    body: str  # the Markdown text after the frontmatter


def load_corpus(data_dir: Path) -> list[Article]:
    """Read every article under data_dir and return them as Article objects."""
    articles = []
    for path in sorted(data_dir.rglob("*.md")):
        if path.name == "index.md":
            continue
        rel_path = path.relative_to(data_dir)
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()

        title = ""
        for line in text.splitlines():
            if line.startswith("title:"):
                title = line.removeprefix("title:").strip().strip('"')
                break

        parts = text.split("---", 2)
        body = parts[2].strip()

        articles.append(
            Article(
                path=str(rel_path),
                company=rel_path.parts[0],
                title=title,
                section="",
                body=body,
            )
        )
    return articles
