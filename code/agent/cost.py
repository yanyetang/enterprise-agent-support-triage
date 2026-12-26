"""What a run costs: token counts from each reply, priced per model."""


def request_cost(model: str, usage) -> float:
    """The cost in USD of one request, from the token counts in its reply's usage."""
    return 0.0
