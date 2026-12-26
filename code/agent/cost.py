"""What a run costs: token counts from each reply, priced per model."""

# The token counts a reply's usage reports, in the order a trace lists them.
USAGE_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)

# Prices are in USD per TOKENS_PER_PRICE tokens: input, output, 5-minute cache write, cache read.
TOKENS_PER_PRICE = 1_000_000
# From the Claude pricing page; Claude Haiku 5.5 prices are for prompts up to 100,000 tokens.
PRICES = {
    "claude-haiku-5-5": {
        "input": 0.10,
        "output": 0.50,
        "cache_write": 0.125,
        "cache_read": 0.01,
    },
    "claude-opus-5-5": {
        "input": 4.00,
        "output": 20.00,
        "cache_write": 5.00,
        "cache_read": 0.20,
    },
}

# Models whose prompts over LONG_PROMPT_TOKENS (input, cache writes and cache reads) pay higher prices.
LONG_PROMPT_TOKENS = 100_000
LONG_PROMPT_PRICES = {
    "claude-haiku-5-5": {
        "input": 0.50,
        "output": 2.50,
        "cache_write": 0.625,
        "cache_read": 0.05,
    }
}


def _prices(model: str, prompt_tokens: int) -> dict:
    """The price list that applies to one request of this model and prompt length."""
    if model not in PRICES:
        # Stops the run on purpose: pricing an unknown model at $0 would hide its spending
        # from the budget limit.
        raise ValueError(f"No prices for model {model!r}; priced models: {', '.join(sorted(PRICES))}.")
    if model in LONG_PROMPT_PRICES and prompt_tokens > LONG_PROMPT_TOKENS:
        return LONG_PROMPT_PRICES[model]
    return PRICES[model]


def token_counts(usage) -> dict:
    """The four token counts in a reply's usage, by name; a count the API left out (None) is 0."""
    return {field: getattr(usage, field) or 0 for field in USAGE_FIELDS}


def request_cost(model: str, usage) -> float:
    """The cost in USD of one request, from the token counts in its reply's usage."""
    counts = token_counts(usage)
    written = counts["cache_creation_input_tokens"]
    read = counts["cache_read_input_tokens"]
    price = _prices(model, counts["input_tokens"] + written + read)
    total = (
        counts["input_tokens"] * price["input"]
        + counts["output_tokens"] * price["output"]
        + written * price["cache_write"]
        + read * price["cache_read"]
    )
    return total / TOKENS_PER_PRICE
