"""Small builders shared by the tests."""

from agent.corpus import Article


def article(path, title="Untitled", body="", section="General"):
    """An Article whose company is the first folder of path."""
    return Article(path=path, company=path.split("/")[0], title=title, section=section, body=body)


def paths(results):
    """The paths of search results, in order."""
    return [result.path for result in results]
