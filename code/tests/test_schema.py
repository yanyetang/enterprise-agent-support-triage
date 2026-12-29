from agent.corpus import load_corpus
from agent.schema import area_of, product_areas
from tests.helpers import DATA_DIR


def test_the_product_areas_of_the_full_corpus_include_the_sample_labels_and_no_raw_folder_names():
    areas = product_areas(load_corpus(DATA_DIR))

    for label in (
        "screen",
        "community",
        "privacy",
        "conversation_management",
        "travel_support",
        "general_support",
        "",
    ):
        assert label in areas
    for raw in ("hackerrank_community", "privacy_and_legal", "claude", "consumer", "small_business", "support"):
        assert raw not in areas
    assert areas == sorted(set(areas))


def test_an_article_directly_under_claude_claude_has_no_area():
    # The release notes sit in claude/claude itself, not in a topic folder, so no area applies.
    assert area_of("claude/claude/release-notes.md") == ""
