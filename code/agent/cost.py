"""What a run costs: token counts from each reply, priced per model."""

# USD per million tokens: input, output, 5-minute cache write, cache read.
# From the Claude pricing page; Claude Haiku 5.5 prices are for prompts up to 100,000 tokens.
PRICES = {
    "claude-haiku-5-5": {
        "input": 0.10,
        "output": 0.50,
        "cache_write": 0.125,
        "cache_read": 0.01,
    }
}


def request_cost(model: str, usage) -> float:
    """The cost in USD of one request, from the token counts in its reply's usage."""
    price = PRICES[model]
    total = (
        usage.input_tokens * price["input"]
        + usage.output_tokens * price["output"]
        + (usage.cache_creation_input_tokens or 0) * price["cache_write"]
        + (usage.cache_read_input_tokens or 0) * price["cache_read"]
    )
    return total / 1_000_000
