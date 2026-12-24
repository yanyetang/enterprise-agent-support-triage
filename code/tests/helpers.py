"""The corpus location and small builders shared by the tests."""

from pathlib import Path

from agent.corpus import Article

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def article(path, title="Untitled", body="", section="General"):
    """An Article whose company is the first folder of path."""
    return Article(path=path, company=path.split("/")[0], title=title, section=section, body=body)


def paths(results):
    """The paths of search results, in order."""
    return [result.path for result in results]
