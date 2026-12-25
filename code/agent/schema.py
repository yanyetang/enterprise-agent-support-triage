"""The shape of Claude's final answer, and the product-area names it may choose from.

The names come from the corpus folders, in snake_case, with a few renames that
match the labels in the sample tickets.
"""

from agent.corpus import Article

RENAMES = {"hackerrank_community": "community", "privacy_and_legal": "privacy"}


def _area(path: str) -> str:
    """The product-area name for one article path, or "" if none applies."""
    parts = path.split("/")
    if parts[0] == "visa":
        return "travel_support" if "travel-support" in path else "general_support"
    if parts[0:2] == ["claude", "claude"]:
        if len(parts) == 3:
            return ""
        name = parts[2]
    else:
        name = parts[1]
    name = name.replace("-", "_")
    return RENAMES.get(name, name)


def product_areas(articles: list[Article]) -> list[str]:
    """The product-area names Claude may choose, sorted; "" means no area applies."""
    return sorted({_area(article.path) for article in articles} | {""})


def answer_schema(areas: list[str]) -> dict:
    """The JSON schema of Claude's final answer, with product_area limited to areas."""
    return {}
