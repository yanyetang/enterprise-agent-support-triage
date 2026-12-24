"""Triage one ticket: Claude works through it with the corpus tools until it answers.

The loop is ours: call Claude, run each tool it asks for, send the result back,
and repeat until it gives the final answer, or the tool-call limit is reached.
"""

import dataclasses
import json

from agent.corpus_tools import Corpus
from agent.search import SearchIndex

MAX_TOKENS = 4000
MAX_TOOL_CALLS = 8


def _run_tool(name: str, tool_input: dict, corpus: Corpus, index: SearchIndex) -> dict:
    """Run one of the tools Claude can ask for, and return its result."""
    if name == "search_corpus":
        found = index.search(tool_input["query"], tool_input.get("company"))
        return {"results": [dataclasses.asdict(result) for result in found]}
    elif name == "read_article":
        return corpus.read_article(tool_input["path"])
    elif name == "list_sections":
        return corpus.list_sections(tool_input["company"])
    elif name == "list_articles":
        return corpus.list_articles(tool_input["company"], tool_input["section"])
    else:
        return {"error": f"No tool named {name!r}."}


def _escalated(justification: str) -> dict:
    """The answer for a ticket the agent could not finish: a human follows up."""
    return {
        "status": "escalated",
        "request_type": "product_issue",
        "product_area": "",
        "response": "Thank you for contacting us. A member of our support team will follow up on your request.",
        "justification": justification,
        "sources": [],
    }


def triage_ticket(
    ticket: dict, client, corpus: Corpus, index: SearchIndex, model: str
) -> dict:
    """The six-field answer for one ticket: status, request type, area, response, justification, sources."""
    messages: list[dict] = [
        {"role": "user", "content": f"{ticket['subject']}\n\n{ticket['issue']}"}
    ]
    tool_calls = 0
    while True:
        response = client.messages.create(
            model=model, messages=messages, max_tokens=MAX_TOKENS
        )
        if response.stop_reason != "tool_use":
            answer = next(
                block.text for block in response.content if block.type == "text"
            )
            return json.loads(answer)
        tool_uses = [block for block in response.content if block.type == "tool_use"]
        if tool_calls + len(tool_uses) > MAX_TOOL_CALLS:
            return _escalated(
                f"Escalated: the tool-call limit ({MAX_TOOL_CALLS}) was reached before an answer was found."
            )
        tool_calls += len(tool_uses)
        messages.append({"role": "assistant", "content": response.content})
        results = [
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": json.dumps(
                    _run_tool(block.name, block.input, corpus, index)
                ),
            }
            for block in tool_uses
        ]
        messages.append({"role": "user", "content": results})
