from agent.corpus_tools import Corpus
from tests.helpers import article


def test_reading_an_unknown_path_returns_an_error_naming_the_path():
    corpus = Corpus([article("visa/lost-card.md", title="Lost card", body="Call us to block your card.")])

    result = corpus.read_article("visa/missing.md")

    assert "visa/missing.md" in result.get("error", "")
