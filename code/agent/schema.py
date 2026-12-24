"""The shape of Claude's final answer, and the product-area names it may choose from.

The names come from the corpus folders, in snake_case, with a few renames that
match the labels in the sample tickets.
"""

from agent.corpus import Article


def product_areas(articles: list[Article]) -> list[str]:
    """The product-area names Claude may choose, sorted; "" means no area applies."""
    return []
