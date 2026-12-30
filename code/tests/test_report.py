import subprocess
import sys
from pathlib import Path

import pytest

from main import write_trace
from report import main, report

CODE_DIR = Path(__file__).resolve().parents[1]


def search_step(query, paths=("visa/support/lost-card.md",), scores=None):
    """A search_corpus call, its results and their scores (best first), as the agent loop saves it in a trace."""
    results = [{"path": path, "title": "Title", "section": "Section", "snippet": "Snippet"} for path in paths]
    scores = scores if scores is not None else [10.0] * len(paths)
    return {"tool": "search_corpus", "input": {"query": query}, "result": {"results": results}, "scores": scores}


def make_trace(steps=(), status="replied", reason="", usage=None, cost=0.0, sources=()):
    """A saved trace with the fields the report reads; tokens and cost default to nothing spent."""
    return {
        "ticket": {"issue": "I lost my card.", "subject": "Lost card", "company": "Visa"},
        "model": "claude-haiku-5-5",
        "steps": list(steps),
        "answer": {"status": status, "justification": "Justification.", "sources": list(sources)},
        "reason": reason,
        "usage": usage or {"input_tokens": 0, "output_tokens": 0},
        "cost": cost,
    }


def test_a_ticket_that_hit_the_tool_call_limit_is_reported_with_that_reason_and_flagged():
    steps = [search_step(f"lost card {n}") for n in range(8)]
    trace = make_trace(steps, status="escalated", reason="tool_call_limit")

    lines = report([trace]).splitlines()

    assert any(line.startswith("Ticket 1: escalated (tool-call limit)") for line in lines), lines
    assert "Ticket 1: hit the tool-call limit" in lines, lines


def test_a_grounding_retry_is_flagged_whether_or_not_the_retried_answer_was_grounded():
    correction = {"correction": "the answer cites visa/support/lost-card.md, which was not opened"}
    still_ungrounded = make_trace([correction], status="escalated", reason="not_grounded")
    fixed_on_retry = make_trace([correction, search_step("lost card")])

    lines = report([still_ungrounded, fixed_on_retry]).splitlines()

    assert any(line.startswith("Ticket 1: escalated (not grounded)") for line in lines), lines
    assert any(line.startswith("Ticket 2: replied") for line in lines), lines
    assert "Ticket 1: needed a grounding retry" in lines, lines
    assert "Ticket 2: needed a grounding retry" in lines, lines


def test_each_ticket_line_shows_its_tool_calls_retries_tokens_and_cost():
    correction = {"correction": "the answer cites no article"}
    steps = [search_step("lost card"), correction, search_step("lost card abroad")]
    tokens = {"input_tokens": 1_200, "output_tokens": 300}
    trace = make_trace(steps, usage=tokens, cost=0.00037)

    lines = report([trace]).splitlines()

    # Two tool calls (the correction is not one), 1,200 + 300 tokens, and the cost to four decimal places.
    assert "Ticket 1: replied; tool calls 2, retries 1, tokens 1,500, cost $0.0004" in lines, lines


@pytest.mark.parametrize(
    ("reason", "words"), [("agent_error", "agent error"), ("policy", "policy"), ("high_risk", "high risk")]
)
def test_an_agent_error_policy_or_high_risk_escalation_is_reported_with_its_reason_in_words(reason, words):
    trace = make_trace(status="escalated", reason=reason)

    lines = report([trace]).splitlines()

    assert any(line.startswith(f"Ticket 1: escalated ({words});") for line in lines), lines


def test_a_search_that_found_nothing_is_flagged_with_its_query():
    steps = [search_step("kubernetes", paths=()), search_step("lost card")]
    trace = make_trace(steps)

    lines = report([trace]).splitlines()

    assert 'Ticket 1: search "kubernetes" found nothing' in lines, lines
    assert not any(line.startswith('Ticket 1: search "lost card"') for line in lines), (
        "a search with results is not flagged"
    )


def test_a_search_whose_top_score_is_under_1_6_per_query_word_is_flagged_as_weak():
    weak = search_step("card declined", scores=[3.0, 2.0])  # 2 words: 3.0 / 2 = 1.5 per word
    # "lost" counts once, as the search counts it: 2 different words, 3.4 / 2 = 1.7 per word.
    strong = search_step("lost lost card", scores=[3.4, 1.0])
    trace = make_trace([weak, strong])

    lines = report([trace]).splitlines()

    assert 'Ticket 1: search "card declined" was weak (1.5 per word)' in lines, lines
    assert not any(line.startswith('Ticket 1: search "lost lost card"') for line in lines), (
        "a search at 1.7 per word is not weak"
    )


def test_only_a_reply_that_rests_on_a_single_source_is_flagged():
    one = ["visa/support/lost-card.md"]
    two = ["visa/support/lost-card.md", "visa/support/travel.md"]
    traces = [
        make_trace(sources=one),
        make_trace(sources=two),
        make_trace(status="escalated", reason="policy", sources=one),
    ]

    lines = report(traces).splitlines()

    assert "Ticket 1: replied on a single source" in lines, lines
    assert not any(line.startswith(("Ticket 2: replied on", "Ticket 3: replied on")) for line in lines), (
        "two sources, or an escalation, are not flagged"
    )


def test_a_ticket_that_searched_more_than_once_lists_its_queries_in_order_after_the_flags():
    correction = {"correction": "the answer cites no article"}
    reworded = make_trace(
        [search_step("lost card"), search_step("stolen card"), correction, search_step("card stolen abroad")],
        sources=["visa/support/lost-card.md"],  # flagged as a single source, so the report has a flag
    )
    searched_once = make_trace([search_step("card declined")])

    lines = report([reworded, searched_once]).splitlines()

    # After the ticket lines and after this ticket's two flags.
    reworded_line = 'Ticket 1 reworded: "lost card" -> "stolen card" -> "card stolen abroad"'
    flag_lines = ["Ticket 1: needed a grounding retry", "Ticket 1: replied on a single source"]
    assert reworded_line in lines, lines
    assert lines.index(reworded_line) > max(lines.index(flag) for flag in flag_lines), lines
    assert not any(line.startswith("Ticket 2 reworded") for line in lines), "one search is not a rewording"


def test_the_command_prints_the_report_for_a_trace_folder_in_ticket_order(tmp_path, capsys):
    # Saved by the agent's own writer, ticket 2 first, so the order comes from the file names.
    # Ticket 2's text sorts first ("escalated" < "replied"), so sorting by content would swap them.
    write_trace(tmp_path, 2, make_trace(status="escalated", reason="tool_call_limit"))
    write_trace(tmp_path, 1, make_trace())

    main(tmp_path)

    # The run summary follows; its lines have their own tests.
    assert capsys.readouterr().out.splitlines()[:3] == [
        "Ticket 1: replied; tool calls 0, retries 0, tokens 0, cost $0.0000",
        "Ticket 2: escalated (tool-call limit); tool calls 0, retries 0, tokens 0, cost $0.0000",
        "Ticket 2: hit the tool-call limit",
    ]


def test_with_no_folder_the_command_reports_the_run_with_the_latest_name(tmp_path, capsys):
    traces = tmp_path / "code" / "traces"
    # The later run is created first, so "most recently created" would pick the wrong one.
    later = traces / "2026-12-28T21-00-00"
    earlier = traces / "2026-12-28T09-00-00"
    for folder in (later, earlier):
        folder.mkdir(parents=True)
    write_trace(later, 1, make_trace(status="escalated", reason="policy"))
    write_trace(earlier, 1, make_trace())

    main(root=tmp_path)

    # The run summary follows; its lines have their own tests.
    assert capsys.readouterr().out.splitlines()[:1] == [
        "Ticket 1: escalated (policy); tool calls 0, retries 0, tokens 0, cost $0.0000",
    ]


def test_a_folder_saved_before_the_report_existed_stops_with_a_message_saying_what_to_do(tmp_path, capsys):
    old = make_trace()
    del old["reason"]  # runs before this report recorded no reason
    write_trace(tmp_path, 1, old)

    with pytest.raises(SystemExit) as stopped:
        main(tmp_path)

    assert str(stopped.value) == (
        f'{tmp_path} was saved before the report existed (no "reason" in ticket-01.json); '
        "run the agent again to get a report"
    )
    assert capsys.readouterr().out == "", "no partial report is printed"


def test_running_report_py_from_the_terminal_with_a_folder_prints_its_report(tmp_path):
    write_trace(tmp_path, 1, make_trace(status="escalated", reason="policy"))

    # The real command, in its own process, as you would type it in code/.
    # check=False: the exit code is asserted below, with the error output as the message.
    command = [sys.executable, "report.py", str(tmp_path)]
    done = subprocess.run(command, check=False, cwd=CODE_DIR, capture_output=True, text=True, timeout=60)

    assert done.returncode == 0, done.stderr
    # The run summary follows; its lines have their own tests.
    assert done.stdout.splitlines()[:1] == [
        "Ticket 1: escalated (policy); tool calls 0, retries 0, tokens 0, cost $0.0000",
    ]


def test_a_run_folder_with_no_ticket_traces_stops_with_a_message(tmp_path, capsys):
    # main.py creates the run's folder before reading the tickets, so a run that stops early leaves it empty.
    with pytest.raises(SystemExit) as stopped:
        main(tmp_path)

    assert str(stopped.value) == f"{tmp_path} has no ticket traces; the run stopped before its first ticket"
    assert capsys.readouterr().out == ""


def test_searches_after_a_correction_and_after_an_empty_search_are_still_checked():
    correction = {"correction": "the answer cites no article"}
    weak = search_step("card declined", scores=[3.0])  # 3.0 / 2 words = 1.5 per word
    trace = make_trace([correction, search_step("kubernetes", paths=()), weak])

    lines = report([trace]).splitlines()

    assert 'Ticket 1: search "kubernetes" found nothing' in lines, lines
    assert 'Ticket 1: search "card declined" was weak (1.5 per word)' in lines, lines


def test_a_search_at_exactly_1_6_per_query_word_is_not_weak():
    trace = make_trace([search_step("card declined", scores=[3.2])])  # 3.2 / 2 words = 1.6

    lines = report([trace]).splitlines()

    assert not any("was weak" in line for line in lines), lines


def test_a_ticket_with_exactly_two_searches_lists_them():
    trace = make_trace([search_step("lost card"), search_step("stolen card")])

    lines = report([trace]).splitlines()

    assert 'Ticket 1 reworded: "lost card" -> "stolen card"' in lines, lines


def test_an_article_cited_by_three_tickets_is_listed_with_their_ticket_numbers():
    # Three different tickets resting on the same article can mean it is used as cover, not as the answer.
    lost_card = "visa/support/lost-card.md"
    traces = [make_trace(sources=[lost_card]) for _ in range(3)]

    lines = report(traces).splitlines()

    assert f"{lost_card} cited by tickets 1, 2, 3" in lines, lines


def test_a_ticket_that_cites_one_article_twice_counts_once_toward_the_three():
    # Two tickets, one of which lists the article twice: two tickets rest on it, so it is not listed.
    lost_card = "visa/support/lost-card.md"
    traces = [make_trace(sources=[lost_card, lost_card]), make_trace(sources=[lost_card])]

    lines = report(traces).splitlines()

    assert not any(line.startswith(f"{lost_card} cited by") for line in lines), lines


def test_the_run_summary_gives_the_share_of_tickets_that_needed_a_grounding_retry():
    # A rise in this share is an early sign that answers are drifting away from the articles.
    correction = {"correction": "the answer cites no article"}
    traces = [make_trace([correction]) for _ in range(3)] + [make_trace() for _ in range(26)]

    lines = report(traces).splitlines()

    # 3 of 29 is 10.3%, shown to the nearest whole percent.
    assert "Grounding retries: 3 of 29 (10%)" in lines, lines


def test_the_run_summary_counts_escalations_by_reason_including_reasons_with_none():
    # Every reason is shown, even at 0, so two runs' lines can be compared side by side.
    traces = [
        make_trace(status="escalated", reason="policy"),
        make_trace(status="escalated", reason="policy"),
        make_trace(status="escalated", reason="not_grounded"),
        make_trace(status="escalated", reason="tool_call_limit"),
        make_trace(status="escalated", reason="high_risk"),
    ] + [make_trace() for _ in range(5)]

    lines = report(traces).splitlines()

    # The reasons in the order the report names them for each ticket.
    expected = "Escalated: 5 of 10 (50%): tool-call limit 1, not grounded 1, agent error 0, policy 2, high risk 1"
    assert expected in lines, lines


def test_the_run_summary_gives_the_share_of_replies_that_rest_on_a_single_source():
    # Out of replies only: an escalation citing one article is not an answer resting on it.
    one = ["visa/support/lost-card.md"]
    two = ["visa/support/lost-card.md", "visa/support/travel.md"]
    traces = [
        make_trace(sources=one),
        make_trace(sources=two),
        make_trace(sources=two),
        make_trace(sources=two),
        make_trace(status="escalated", reason="policy", sources=one),
        make_trace(status="escalated", reason="policy"),
    ]

    lines = report(traces).splitlines()

    assert "Single-source replies: 1 of 4 replies (25%)" in lines, lines


def test_a_run_with_no_replies_shows_0_of_0_single_source_replies_without_a_share():
    # Every ticket escalated: there is nothing to divide by, so only the count is shown.
    traces = [make_trace(status="escalated", reason="policy") for _ in range(2)]

    lines = report(traces).splitlines()

    assert "Single-source replies: 0 of 0 replies" in lines, lines


def test_a_reply_citing_one_article_twice_rests_on_a_single_source():
    # Counted by distinct articles, as the citation list counts them, in the flag and in the summary.
    lost_card = "visa/support/lost-card.md"
    trace = make_trace(sources=[lost_card, lost_card])

    lines = report([trace]).splitlines()

    assert "Ticket 1: replied on a single source" in lines, lines
    assert "Single-source replies: 1 of 1 replies (100%)" in lines, lines
