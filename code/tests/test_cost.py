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


@pytest.mark.parametrize(
    "input_tokens, expected",
    [
        # 60,000 + 10,000 written + 30,000 read = exactly 100,000: still the normal prices.
        # 60,000 × 0.10 + 10,000 × 0.125 + 30,000 × 0.01 + 1,000 × 0.50 = 8,050 per million
        (60_000, 0.00805),
        # One token more is over 100,000: input $0.50, output $2.50, cache write $0.625, cache read $0.05.
        # 60,001 × 0.50 + 10,000 × 0.625 + 30,000 × 0.05 + 1,000 × 2.50 = 40,250.5 per million
        (60_001, 0.0402505),
    ],
    ids=["exactly-100k", "over-100k"],
)
def test_a_haiku_prompt_over_100k_tokens_costs_the_long_prompt_prices(input_tokens, expected):
    # The prompt length counts input, cache writes and cache reads; output does not count.
    counts = usage(
        input_tokens=input_tokens, output_tokens=1_000, cache_creation_input_tokens=10_000, cache_read_input_tokens=30_000
    )

    assert request_cost("claude-haiku-5-5", counts) == pytest.approx(expected)
