import time

import pytest

from agent.corpus import load_corpus
from agent.search import SearchIndex
from tests.helpers import DATA_DIR, article, paths


def test_a_different_form_of_a_word_still_matches():
    index = SearchIndex(
        [
            article("hackerrank/interviews.md", title="Interviews", body="You can reschedule an interview."),
            article("hackerrank/billing.md", title="Billing", body="Update your payment card."),
        ]
    )

    results = index.search("rescheduling")

    assert paths(results) == ["hackerrank/interviews.md"]


def test_an_article_about_the_word_ranks_above_one_that_mentions_it_in_passing():
    in_passing = (
        "Visa cards work abroad. " * 5
        + "If a refund is late, contact your bank. "
        + "Keep your card safe when you travel. " * 5
    )
    about_refunds = "How refunds work. A refund goes back to your card. Most refunds take five days."
    index = SearchIndex(
        [
            article("visa/travel.md", body=in_passing),
            article("visa/refunds.md", body=about_refunds),
        ]
    )

    results = index.search("refund")

    assert paths(results) == ["visa/refunds.md", "visa/travel.md"]


def test_a_rare_query_word_counts_more_than_a_common_one():
    index = SearchIndex(
        [
            article("hackerrank/account.md", body="Open your account settings page."),
            article("hackerrank/sso.md", body="Open your sso settings page."),
            article("hackerrank/billing.md", body="Account billing."),
            article("hackerrank/teams.md", body="Account teams."),
        ]
    )

    results = index.search("account sso")

    assert results[0].path == "hackerrank/sso.md"


@pytest.mark.parametrize("field", ["title", "section"])
def test_a_match_in_the_title_or_section_ranks_above_a_match_in_the_body(field):
    in_body = article("hackerrank/body.md", body="Change your password here.")
    in_field = article("hackerrank/field.md", body="Change your settings here.", **{field: "Password"})
    index = SearchIndex([in_body, in_field])

    results = index.search("password")

    assert paths(results) == ["hackerrank/field.md", "hackerrank/body.md"]


def test_a_company_limits_the_search_to_that_company():
    index = SearchIndex(
        [
            article("claude/ios/lock-screen.md", title="Lock screen widgets"),
            article("hackerrank/screen/invite.md", title="Invite candidates to a screen test"),
        ]
    )

    everywhere = index.search("screen")
    hackerrank_only = index.search("screen", company="hackerrank")

    assert len(everywhere) == 2
    assert paths(hackerrank_only) == ["hackerrank/screen/invite.md"]


def test_tied_articles_come_back_in_corpus_order_every_time():
    same_text = "Reset your password from the login page."
    index = SearchIndex(
        [
            article("claude/a-reset.md", body=same_text),
            article("claude/b-reset.md", body=same_text),
            article("claude/c-reset.md", body=same_text),
        ]
    )

    first = index.search("password")
    second = index.search("password")

    assert paths(first) == ["claude/a-reset.md", "claude/b-reset.md", "claude/c-reset.md"]
    assert first == second


@pytest.mark.parametrize("query", ["kubernetes", "", "?!"], ids=["unknown word", "empty", "punctuation only"])
def test_a_query_that_matches_nothing_returns_no_results(query):
    index = SearchIndex(
        [
            article("visa/lost-card.md", title="Lost or stolen card", body="Call us to block your card."),
        ]
    )

    assert index.search(query) == []


def test_an_empty_corpus_returns_no_results():
    assert SearchIndex([]).search("card") == []


def test_the_snippet_is_the_first_ordinary_line_with_a_query_word():
    body = (
        "# Rescheduling\n\n"
        "_Last updated: Sep 29, 2025_\n\n"
        "Interviews are listed on the Interviews page.\n\n"
        "You can reschedule an interview to a different time.\n\n"
        "Rescheduling sends an email to the candidate."
    )
    index = SearchIndex([article("hackerrank/reschedule.md", title="Rescheduling", body=body)])

    [result] = index.search("rescheduling")

    assert result.snippet == "You can reschedule an interview to a different time."


@pytest.mark.parametrize(
    "body, query, expected",
    [
        (
            "_Last updated: Sep 29, 2025_\n\nThe page was updated last night.",
            "updated",
            "The page was updated last night.",
        ),
        (
            "1.  Open the page.\n\n    ![image.png](https://assets.example.com/shot.png)\n\n    The image shows the settings.",
            "image",
            "The image shows the settings.",
        ),
    ],
    ids=["date line", "indented image"],
)
def test_the_snippet_skips_date_and_image_lines_even_when_they_match(body, query, expected):
    index = SearchIndex([article("hackerrank/page.md", body=body)])

    [result] = index.search(query)

    assert result.snippet == expected


def test_a_match_only_in_the_title_shows_the_first_ordinary_line():
    body = (
        "# Two-step sign-in\n\n"
        "_Last updated: Sep 29, 2025_\n\n"
        "Protect your account with a second step.\n\n"
        "You need a phone."
    )
    index = SearchIndex([article("claude/2fa.md", title="Two-factor authentication", body=body)])

    [result] = index.search("authentication")

    assert result.snippet == "Protect your account with a second step."


def test_a_long_snippet_is_cut_to_200_characters():
    long_line = "Your card can be blocked " + "at any branch " * 20
    index = SearchIndex([article("visa/block.md", body=long_line)])

    [result] = index.search("card")

    assert len(result.snippet) == 200
    assert result.snippet.startswith("Your card can be blocked at any branch")


def test_the_index_of_the_full_corpus_builds_in_under_two_seconds():
    articles = load_corpus(DATA_DIR)

    start = time.perf_counter()
    SearchIndex(articles)
    seconds = time.perf_counter() - start

    assert len(articles) == 770
    assert seconds < 2.0


def test_with_the_same_word_count_the_shorter_article_ranks_first():
    longer = "Cancel your plan anytime. " + "Billing happens on the first day of each month. " * 4
    index = SearchIndex(
        [
            article("claude/long.md", body=longer),
            article("claude/short.md", body="Cancel your plan anytime."),
        ]
    )

    results = index.search("cancel")

    assert paths(results) == ["claude/short.md", "claude/long.md"]


def test_a_second_mention_outweighs_a_few_extra_words():
    index = SearchIndex(
        [
            article("visa/once.md", body="Refund policy."),
            article("visa/twice.md", body="Refund policy. Refund fee is charged once a year."),
        ]
    )

    results = index.search("refund")

    assert paths(results) == ["visa/twice.md", "visa/once.md"]


def test_scored_search_gives_each_matching_article_with_a_positive_score_best_first():
    index = SearchIndex(
        [
            article("visa/travel.md", title="Travel", section="Abroad", body="If a refund is late, call your bank."),
            article("visa/refunds.md", title="Refunds", section="Billing", body="A refund goes back to your card."),
            article("visa/lost-card.md", title="Lost card", section="Support", body="Call us to block your card."),
        ]
    )

    scored = index.search_with_scores("refund")

    # The refunds article matches in its title too, so it ranks first; the lost-card article does not match.
    assert [(result.path, result.title, result.section) for _score, result in scored] == [
        ("visa/refunds.md", "Refunds", "Billing"),
        ("visa/travel.md", "Travel", "Abroad"),
    ]
    scores = [score for score, _result in scored]
    assert all(score > 0 for score in scores), scores
    assert scores == sorted(scores, reverse=True), scores


def test_a_search_returns_five_results_unless_given_another_limit():
    index = SearchIndex([article(f"visa/refund-{n}.md", body="How a refund works.") for n in range(6)])

    assert len(index.search_with_scores("refund")) == 5, "the agent's searches rely on this default"
    assert len(index.search("refund")) == 5
    assert len(index.search("refund", limit=2)) == 2
