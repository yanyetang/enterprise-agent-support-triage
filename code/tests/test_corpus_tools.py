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
