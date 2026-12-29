"""The shape of Claude's final answer, and the product-area names it may choose from.

The names come from the corpus folders, in snake_case, with a few renames that
match the labels in the sample tickets.
"""

from agent.corpus import Article

STATUSES = ("replied", "escalated")
REQUEST_TYPES = ("product_issue", "feature_request", "bug", "invalid")
AREA_RENAMES = {"hackerrank_community": "community", "privacy_and_legal": "privacy"}


def area_of(path: str) -> str:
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
    return AREA_RENAMES.get(name, name)


def product_areas(articles: list[Article]) -> list[str]:
    """The product-area names Claude may choose, sorted; "" means no area applies."""
    return sorted({area_of(article.path) for article in articles} | {""})


def answer_schema(areas: list[str]) -> dict:
    """The JSON schema of Claude's final answer, with product_area limited to areas."""
    return {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": list(STATUSES),
                "description": "replied if the articles answer the ticket; escalated if a human must act.",
            },
            "request_type": {
                "type": "string",
                "enum": list(REQUEST_TYPES),
                "description": "What kind of request the ticket is.",
            },
            "product_area": {
                "type": "string",
                "enum": areas,
                "description": "The product area the ticket belongs to, or '' if none applies.",
            },
            "response": {
                "type": "string",
                "description": "The reply to the customer, based only on the articles read.",
            },
            "justification": {
                "type": "string",
                "description": "Why this status and response were chosen, for the support team.",
            },
            "sources": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "status",
            "request_type",
            "product_area",
            "response",
            "justification",
            "sources",
        ],
        "additionalProperties": False,
    }
