from agent.corpus_tools import Corpus
from tests.helpers import article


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
