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

        try:
            frontmatter, body = text.removeprefix("---\n").split("\n---\n", 1)
        except ValueError as err:
            raise ValueError(
                f"{rel_path}: no closing '---' line after the frontmatter"
            ) from err
        body = body.strip()

        title = ""
        breadcrumbs = []
        for line in frontmatter.splitlines():
            if line.startswith("title:"):
                title = line.removeprefix("title:").strip().strip('"')
            elif line.startswith("  - "):
                breadcrumbs.append(line.removeprefix("  - ").strip().strip('"'))
        if breadcrumbs:
            section = " / ".join(breadcrumbs[:2])
        else:
            folders = rel_path.parts[1:-1]
            names = [folder.replace("-", " ").title() for folder in folders[:2]]
            section = " / ".join(names) or "General"
        articles.append(
            Article(
                path=rel_path.as_posix(),
                company=rel_path.parts[0],
                title=title,
                section=section,
                body=body,
            )
        )
    return articles
