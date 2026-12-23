from agent.corpus import Article
from agent.search import SearchIndex


def article(path, title="Untitled", body="", section="General"):
    """An Article whose company is the first folder of path."""
    return Article(path=path, company=path.split("/")[0], title=title, section=section, body=body)


def test_a_different_form_of_a_word_still_matches():
    index = SearchIndex([
        article("hackerrank/interviews.md", title="Interviews", body="You can reschedule an interview."),
        article("hackerrank/billing.md", title="Billing", body="Update your payment card."),
    ])

    results = index.search("rescheduling")

    assert [result.path for result in results] == ["hackerrank/interviews.md"]
