import json

from agent.corpus_tools import Corpus
from agent.search import SearchIndex
from agent.triage import triage_ticket
from tests.helpers import FakeClaude, article, last_tool_result, reply, text, tool_call

LOST_CARD = article(
    "visa/support/lost-card.md",
    title="Lost or stolen card",
    body="Call Visa Global Customer Assistance to block your card.",
    section="Support",
)
TICKET = {"issue": "I lost my card abroad. What do I do?", "subject": "Lost card", "company": "Visa"}


def triage(claude, articles=(LOST_CARD,)):
    return triage_ticket(
        TICKET, claude, Corpus(list(articles)), SearchIndex(list(articles)), model="claude-haiku-5-5"
    )


def test_a_ticket_that_needs_a_search_and_a_read_gets_claudes_answer_after_both_tools_ran():
    answer = {
        "status": "replied",
        "request_type": "product_issue",
        "product_area": "general_support",
        "response": "Call Visa Global Customer Assistance to block your card.",
        "justification": "The lost-card article gives the number to call.",
        "sources": ["visa/support/lost-card.md"],
    }
    claude = FakeClaude(
        [
            reply(tool_call("search_corpus", {"query": "lost card", "company": "visa"}, "call_1")),
            reply(tool_call("read_article", {"path": "visa/support/lost-card.md"}, "call_2")),
            reply(text(json.dumps(answer))),
        ]
    )

    result = triage(claude)

    assert result == answer
    search_result = last_tool_result(claude.requests[1])
    assert search_result["tool_use_id"] == "call_1"
    assert "visa/support/lost-card.md" in search_result["content"]
    read_result = last_tool_result(claude.requests[2])
    assert read_result["tool_use_id"] == "call_2"
    assert "Call Visa Global Customer Assistance" in read_result["content"]
