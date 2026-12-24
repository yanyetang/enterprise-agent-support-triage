from pathlib import Path

import pytest

from agent.corpus import load_corpus
from agent.corpus_tools import Corpus
from tests.helpers import article

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_reading_an_unknown_path_returns_an_error_naming_the_path():
    corpus = Corpus([article("visa/lost-card.md", title="Lost card", body="Call us to block your card.")])

    result = corpus.read_article("visa/missing.md")

    assert "visa/missing.md" in result.get("error", "")


def test_reading_a_known_path_returns_its_title_and_full_body():
    body = "Call us to block your card.\n\n## Abroad\n\nUse the number on the back of your card."
    corpus = Corpus(
        [
            article("visa/lost-card.md", title="Lost card", body=body),
            article("visa/travel.md", title="Travel", body="Tell us before you travel."),
        ]
    )

    result = corpus.read_article("visa/lost-card.md")

    assert result == {"title": "Lost card", "body": body}


def test_sections_are_listed_alphabetically_with_their_article_counts():
    corpus = Corpus(
        [
            article("claude/usage/limits.md", section="Usage"),
            article("claude/billing/invoices.md", section="Billing"),
            article("claude/usage/tokens.md", section="Usage"),
            article("visa/accounts/open.md", section="Accounts"),
        ]
    )

    result = corpus.list_sections("claude")

    assert result == {"sections": {"Billing": 1, "Usage": 2}}
    assert list(result["sections"]) == ["Billing", "Usage"]


def test_the_sections_of_the_three_companies_cover_all_770_articles():
    corpus = Corpus(load_corpus(DATA_DIR))

    total = sum(
        sum(corpus.list_sections(company)["sections"].values())
        for company in ("hackerrank", "claude", "visa")
    )

    assert total == 770


@pytest.mark.parametrize(
    "listing",
    [
        lambda corpus: corpus.list_sections("stripe"),
        lambda corpus: corpus.list_articles("stripe", "Cards"),
    ],
    ids=["sections", "articles"],
)
def test_listing_an_unknown_company_returns_an_error_listing_the_valid_ones(listing):
    corpus = Corpus(
        [
            article("visa/lost-card.md", section="Cards"),
            article("claude/billing/invoices.md", section="Billing"),
        ]
    )

    result = listing(corpus)

    assert list(result) == ["error"]
    assert "stripe" in result["error"]
    assert "'claude', 'visa'" in result["error"]


def test_articles_of_one_section_are_listed_by_path_with_titles_in_corpus_order():
    corpus = Corpus(
        [
            article("visa/cards/stolen.md", title="Stolen card", section="Cards"),
            article("visa/travel/abroad.md", title="Abroad", section="Travel"),
            article("claude/cards/gift.md", title="Gift cards", section="Cards"),
            article("visa/cards/lost.md", title="Lost card", section="Cards"),
        ]
    )

    result = corpus.list_articles("visa", "Cards")

    assert result == {
        "articles": {
            "visa/cards/stolen.md": "Stolen card",
            "visa/cards/lost.md": "Lost card",
        }
    }
    assert list(result["articles"]) == ["visa/cards/stolen.md", "visa/cards/lost.md"]


def test_listing_an_unknown_section_returns_an_error_listing_that_companys_sections():
    corpus = Corpus(
        [
            article("visa/travel/abroad.md", section="Travel"),
            article("visa/cards/lost.md", section="Cards"),
            article("claude/billing/invoices.md", section="Billing"),
        ]
    )

    result = corpus.list_articles("visa", "Billing")

    assert list(result) == ["error"]
    assert "'Billing'" in result["error"]
    assert "'Cards', 'Travel'" in result["error"]


def test_the_valid_companies_in_an_error_are_listed_alphabetically():
    corpus = Corpus(
        [
            article("visa/a.md"),
            article("hackerrank/a.md"),
            article("zendesk/a.md"),
            article("claude/a.md"),
            article("stripe/a.md"),
        ]
    )

    result = corpus.list_sections("acme")

    assert "'claude', 'hackerrank', 'stripe', 'visa', 'zendesk'" in result["error"]
