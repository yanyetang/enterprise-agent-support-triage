"""Triage one ticket: Claude works through it with the corpus tools until it answers.

The loop is ours: call Claude, run each tool it asks for, send the result back,
and repeat until it gives the final answer, or the tool-call limit is reached.
"""

import dataclasses
import html
import json

import anthropic

from agent.corpus_tools import Corpus
from agent.cost import USAGE_FIELDS, request_cost, token_counts
from agent.prompt import SYSTEM_PROMPT
from agent.risk import high_risk_topic
from agent.schema import answer_schema, area_of
from agent.search import SearchIndex

MAX_TOKENS = 4000
# A five-minute cache, used twice in every request: the instructions and tools are cached once for every ticket,
# and the whole request for the same ticket's next request. A cache read costs a tenth of the input price.
CACHE_CONTROL = {"type": "ephemeral"}
MAX_TOOL_CALLS = 8
AGENT_ERROR = "agent error:"


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """Define a tool that Claude can use."""
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
    }


def _tool_definitions(companies: list[str]) -> list[dict]:
    """The four tools Claude can use to browse and read the corpus."""
    company = {
        "type": "string",
        "enum": companies,
        "description": "The company, in lowercase.",
    }
    return [
        _tool(
            name="search_corpus",
            description="Search the corpus for articles relevant to a query. Leave out company to search all companies.",
            properties={
                "query": {"type": "string", "description": "The search query."},
                "company": company,
            },
            required=["query"],
        ),
        _tool(
            name="read_article",
            description="Read one article's title and full text, by its path.",
            properties={
                "path": {
                    "type": "string",
                    "description": "The article's path, as returned by search_corpus or list_articles.",
                }
            },
            required=["path"],
        ),
        _tool(
            name="list_sections",
            description="List a company's sections, each with how many articles it holds.",
            properties={
                "company": company,
            },
            required=["company"],
        ),
        _tool(
            name="list_articles",
            description="List the titles and paths of the articles in one section.",
            properties={
                "company": company,
                "section": {
                    "type": "string",
                    "description": ("The section whose articles to list. Use list_sections to find valid sections."),
                },
            },
            required=["company", "section"],
        ),
    ]


def _run_tool(name: str, tool_input: dict, corpus: Corpus, index: SearchIndex) -> tuple[dict, dict]:
    """Run one of the tools Claude can ask for: its result for Claude, and extra fields for the trace only."""
    if name == "search_corpus":
        scored = index.search_with_scores(tool_input["query"], tool_input.get("company"))
        results = [dataclasses.asdict(result) for _score, result in scored]
        return {"results": results}, {"scores": [score for score, _result in scored]}
    elif name == "read_article":
        return corpus.read_article(tool_input["path"]), {}
    elif name == "list_sections":
        return corpus.list_sections(tool_input["company"]), {}
    elif name == "list_articles":
        return corpus.list_articles(tool_input["company"], tool_input["section"]), {}
    else:
        return {"error": f"No tool named {name!r}."}, {}


def _tool_result(block, output: dict) -> dict:
    """Wrap one tool's output for Claude, as the answer to the block that asked for it; errors are flagged."""
    return {
        "type": "tool_result",
        "tool_use_id": block.id,
        "content": json.dumps(output),
        "is_error": "error" in output,
    }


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


def _high_risk(answer: dict, topic: str) -> dict:
    """A handoff for a ticket on a high-risk topic; Claude's request type and the product area are kept."""
    justification = f"Escalated: the ticket is about {topic}, a high-risk topic that a person must handle."
    return _escalated(justification) | {
        "request_type": answer["request_type"],
        "product_area": answer["product_area"],
    }


def _agent_error(reason: str) -> dict:
    """The answer for a ticket that failed for a technical reason, labelled so the run can count it."""
    return _escalated(f"{AGENT_ERROR} {reason}")


def is_agent_error(answer: dict) -> bool:
    """Whether an answer (or output row) records an agent error rather than Claude's decision."""
    return answer["justification"].startswith(AGENT_ERROR)


def _ticket_message(ticket: dict) -> str:
    """The ticket fenced in <ticket> tags, its text escaped so it cannot close a tag."""
    fields = "\n".join(
        f"<{name}>{html.escape(ticket[name], quote=False)}</{name}>" for name in ("company", "subject", "issue")
    )
    return f"<ticket>\n{fields}\n</ticket>"


def _final_answer(reply) -> dict:
    """The answer in Claude's final reply: the JSON in its text block."""
    if reply.stop_reason == "refusal":
        # A refusal almost always means a harmful request, so it is labelled invalid; a person still checks it.
        return _agent_error("refusal: Claude declined to answer this ticket.") | {"request_type": "invalid"}
    if reply.stop_reason != "end_turn":
        return _agent_error(f"unexpected stop_reason {reply.stop_reason!r} in final reply.")
    text = next(block.text for block in reply.content if block.type == "text")
    return json.loads(text)


def _grounding_problem(answer: dict, opened: set[str]) -> str:
    """Why an answer is not grounded, or "" if it is.

    Every cited article must have been opened, and a reply must cite at least one,
    unless it is invalid (chit-chat, out of scope, harmful).
    """
    unopened = [path for path in answer["sources"] if path not in opened]
    if unopened:
        return f"it cites articles never opened: {', '.join(unopened)}"
    if answer["status"] == "replied" and answer["request_type"] != "invalid" and not answer["sources"]:
        return "it cites no article"
    return ""


def _correction_message(problem: str) -> str:
    """The message asking Claude to fix an answer that is not grounded."""
    return (
        f"Your answer is not grounded: {problem}. "
        "Read each article you rely on with read_article and list its path in sources, then answer again."
    )


def _send_correction(trace: dict, messages: list[dict], reply, problem: str) -> None:
    """Ask Claude once to fix an ungrounded answer: record why, send its answer back, then the correction."""
    trace["steps"].append({"correction": problem})
    messages.append({"role": "assistant", "content": reply.content})
    messages.append({"role": "user", "content": _correction_message(problem)})


def _new_trace(ticket: dict, model: str) -> dict:
    """An empty trace for one ticket: steps, answer, tokens and cost are filled in as it runs."""
    return {
        "ticket": ticket,
        "model": model,
        "steps": [],
        "answer": None,
        "usage": dict.fromkeys(USAGE_FIELDS, 0),
        "cost": 0.0,
    }


def _add_usage(trace: dict, usage) -> None:
    """Add one reply's tokens and cost to the trace."""
    for field, count in token_counts(usage).items():
        trace["usage"][field] += count
    trace["cost"] += request_cost(trace["model"], usage)


def _finish(trace: dict, answer: dict, reason: str) -> tuple[dict, dict]:
    """The answer and the completed trace, with why the ticket ended ("" when nothing went wrong)."""
    trace["answer"] = answer
    trace["reason"] = reason
    return answer, trace


def triage_ticket(ticket: dict, client, corpus: Corpus, index: SearchIndex, model: str) -> tuple[dict, dict]:
    """The six-field answer for one ticket, and its trace: tool calls, answer, tokens and cost."""
    trace = _new_trace(ticket, model)
    messages: list[dict] = [{"role": "user", "content": _ticket_message(ticket)}]
    tools = _tool_definitions(corpus.companies)
    output_config = {"format": {"type": "json_schema", "schema": answer_schema()}}
    system = [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": CACHE_CONTROL}]
    tool_calls = 0
    opened: set[str] = set()
    correction_sent = False
    while True:
        try:
            reply = client.messages.create(
                output_config=output_config,
                model=model,
                system=system,
                messages=messages,
                max_tokens=MAX_TOKENS,
                tools=tools,
                cache_control=CACHE_CONTROL,
            )
        except anthropic.APIError as error:
            return _finish(
                trace, _agent_error(f"the Claude API failed ({type(error).__name__}: {error})."), "agent_error"
            )
        _add_usage(trace, reply.usage)
        if reply.stop_reason != "tool_use":
            answer = _final_answer(reply)
            problem = _grounding_problem(answer, opened)
            if problem and not correction_sent:
                correction_sent = True
                _send_correction(trace, messages, reply, problem)
                continue
            reason = ""
            if problem:
                answer = _escalated(f"Escalated: the answer was not grounded; {problem}.")
                reason = "not_grounded"
            elif is_agent_error(answer):
                reason = "agent_error"
            else:
                answer["product_area"] = area_of(answer["sources"][0]) if answer["sources"] else ""
                # A request Claude declined as invalid (harmful, out of scope) keeps the decline.
                topic = high_risk_topic(ticket) if answer["request_type"] != "invalid" else ""
                if topic:
                    answer = _high_risk(answer, topic)
                    reason = "high_risk"
                elif answer["status"] == "escalated":
                    reason = "policy"
            return _finish(trace, answer, reason)
        tool_uses = [block for block in reply.content if block.type == "tool_use"]
        if tool_calls + len(tool_uses) > MAX_TOOL_CALLS:
            return _finish(
                trace,
                _escalated(
                    f"Escalated: the tool-call limit ({MAX_TOOL_CALLS}) was reached before an answer was found."
                ),
                "tool_call_limit",
            )
        tool_calls += len(tool_uses)
        messages.append({"role": "assistant", "content": reply.content})
        results = []
        for block in tool_uses:
            output, extras = _run_tool(block.name, block.input, corpus, index)
            if block.name == "read_article" and "error" not in output:
                opened.add(block.input["path"])
            trace["steps"].append({"tool": block.name, "input": block.input, "result": output, **extras})
            results.append(_tool_result(block, output))
        messages.append({"role": "user", "content": results})
