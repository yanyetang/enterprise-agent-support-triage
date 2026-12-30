"""The run report: where the agent struggled, read from a run's saved traces alone (no API calls)."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from agent.search import tokenize
from main import ROOT

# Why a ticket was escalated, as the agent loop records it in the trace, in readable words.
REASONS = {
    "tool_call_limit": "tool-call limit",
    "not_grounded": "not grounded",
    "agent_error": "agent error",
    "policy": "policy",
    "high_risk": "high risk",
}

# A search is weak when its top score per query word is below this.
# Chosen from the first three runs' 31 queries: the five weakest were never used; the first used one was 1.73.
# Revisit after a larger run.
WEAK_SCORE_PER_WORD = 1.6

# An article cited by at least this many tickets is listed: different tickets resting on one article
# can mean it is cited as cover rather than as the answer.
MANY_CITATIONS = 3


def _rests_on_one_article(answer: dict) -> bool:
    """Whether the answer cites exactly one article, however many times it lists it."""
    return len(set(answer["sources"])) == 1


def _flags(n: int, trace: dict, retries: int) -> list[str]:
    """Ticket n's flags: the tool-call limit, a grounding retry, a single source, then each empty or weak search."""
    flags = []
    if trace["reason"] == "tool_call_limit":
        flags.append(f"Ticket {n}: hit the tool-call limit")
    if retries:
        flags.append(f"Ticket {n}: needed a grounding retry")
    answer = trace["answer"]
    if answer["status"] == "replied" and _rests_on_one_article(answer):
        flags.append(f"Ticket {n}: replied on a single source")
    for step in trace["steps"]:
        if step.get("tool") != "search_corpus":
            continue
        query = step["input"]["query"]
        if not step["result"]["results"]:
            flags.append(f'Ticket {n}: search "{query}" found nothing')
            continue
        per_word = step["scores"][0] / len(set(tokenize(query)))
        if per_word < WEAK_SCORE_PER_WORD:
            flags.append(f'Ticket {n}: search "{query}" was weak ({per_word:.1f} per word)')
    return flags


def _much_cited(traces: list[dict]) -> list[str]:
    """A line for each article cited by MANY_CITATIONS or more tickets, with their ticket numbers."""
    citing = defaultdict(list)  # article path -> the tickets that cite it
    for n, trace in enumerate(traces, start=1):
        for path in dict.fromkeys(trace["answer"]["sources"]):  # each article once per ticket, in order
            citing[path].append(n)
    return [
        f"{path} cited by tickets " + ", ".join(map(str, tickets))
        for path, tickets in citing.items()
        if len(tickets) >= MANY_CITATIONS
    ]


def _summary(traces: list[dict]) -> list[str]:
    """The run's grounding retries, escalations by reason and single-source replies."""
    total = len(traces)
    retried = sum(1 for trace in traces if any("correction" in step for step in trace["steps"]))
    escalated = sum(1 for trace in traces if trace["answer"]["status"] == "escalated")
    reasons = Counter(trace["reason"] for trace in traces)
    by_reason = ", ".join(f"{words} {reasons[reason]}" for reason, words in REASONS.items())
    replies = [trace["answer"] for trace in traces if trace["answer"]["status"] == "replied"]
    single = sum(1 for answer in replies if _rests_on_one_article(answer))
    # With no replies there is no share to give, only the count.
    single_share = f" ({single / len(replies):.0%})" if replies else ""
    return [
        f"Grounding retries: {retried} of {total} ({retried / total:.0%})",
        f"Escalated: {escalated} of {total} ({escalated / total:.0%}): {by_reason}",
        f"Single-source replies: {single} of {len(replies)} replies{single_share}",
    ]


def report(traces: list[dict]) -> str:
    """One run's report, in ticket order: ticket lines, flags, reworded queries, much-cited articles, summary."""
    lines, flags, reworded = [], [], []
    for n, trace in enumerate(traces, start=1):
        tool_calls = sum(1 for step in trace["steps"] if "tool" in step)
        retries = sum(1 for step in trace["steps"] if "correction" in step)
        tokens = sum(trace["usage"].values())
        line = f"Ticket {n}: {trace['answer']['status']}"
        if trace["reason"]:
            line += f" ({REASONS[trace['reason']]})"
        line += f"; tool calls {tool_calls}, retries {retries}, tokens {tokens:,}, cost ${trace['cost']:.4f}"
        lines.append(line)
        flags.extend(_flags(n, trace, retries))
        queries = [step["input"]["query"] for step in trace["steps"] if step.get("tool") == "search_corpus"]
        if len(queries) > 1:
            reworded.append(f"Ticket {n} reworded: " + " -> ".join(f'"{query}"' for query in queries))
    return "\n".join(lines + flags + reworded + _much_cited(traces) + _summary(traces))


def main(folder: Path | None = None, root: Path = ROOT) -> None:
    """Print the report for a run's trace folder; the newest folder under code/traces when none is given."""
    if folder is None:
        # Run folders are named by start time (2026-12-28T22-06-09), so the greatest name is the newest run.
        folder = max((root / "code" / "traces").iterdir())
    paths = sorted(folder.glob("ticket-*.json"))
    if not paths:
        sys.exit(f"{folder} has no ticket traces; the run stopped before its first ticket")
    traces = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    # One run is saved by one version of the agent: if ticket 1 has a reason, so does every ticket.
    if "reason" not in traces[0]:
        sys.exit(
            f'{folder} was saved before the report existed (no "reason" in {paths[0].name}); '
            "run the agent again to get a report"
        )
    print(report(traces))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
