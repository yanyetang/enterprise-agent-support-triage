from types import SimpleNamespace

import pytest

from agent.cost import request_cost


def usage(input_tokens=0, output_tokens=0, cache_creation_input_tokens=0, cache_read_input_tokens=0):
    """The token counts a reply reports, as in its usage field."""
    return SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_creation_input_tokens=cache_creation_input_tokens,
        cache_read_input_tokens=cache_read_input_tokens,
    )


def test_known_token_counts_cost_what_the_haiku_price_list_says():
    # Claude Haiku 5.5, prompts up to 100,000 tokens, per million tokens:
    # input $0.10, output $0.50, 5-minute cache write $0.125, cache read $0.01.
    counts = usage(
        input_tokens=10_000, output_tokens=2_000, cache_creation_input_tokens=4_000, cache_read_input_tokens=20_000
    )

    # 10,000 × 0.10 + 2,000 × 0.50 + 4,000 × 0.125 + 20,000 × 0.01 = 2,700 per million = $0.0027
    assert request_cost("claude-haiku-5-5", counts) == pytest.approx(0.0027)
