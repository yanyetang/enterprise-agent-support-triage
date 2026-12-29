from report import report


def search_step(query, paths=("visa/support/lost-card.md",)):
    """A search_corpus call and its results, as the agent loop saves it in a trace."""
    results = [{"path": path, "title": "Title", "section": "Section", "snippet": "Snippet"} for path in paths]
    return {"tool": "search_corpus", "input": {"query": query}, "result": {"results": results}}


def make_trace(steps=(), status="replied", reason="", cost=0.0):
    """A saved trace with the fields the report reads; tokens and cost default to nothing spent."""
    return {
        "ticket": {"issue": "I lost my card.", "subject": "Lost card", "company": "Visa"},
        "model": "claude-haiku-5-5",
        "steps": list(steps),
        "answer": {"status": status, "justification": "Justification.", "sources": []},
        "reason": reason,
        "usage": {"input_tokens": 0, "output_tokens": 0},
        "cost": cost,
    }


def test_a_ticket_that_hit_the_tool_call_limit_is_reported_with_that_reason_and_flagged():
    steps = [search_step(f"lost card {n}") for n in range(8)]
    trace = make_trace(steps, status="escalated", reason="tool_call_limit")

    lines = report([trace]).splitlines()

    assert any(line.startswith("Ticket 1: escalated (tool-call limit)") for line in lines), lines
    assert "Ticket 1: hit the tool-call limit" in lines, lines
