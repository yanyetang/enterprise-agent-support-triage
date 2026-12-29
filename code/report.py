"""The run report: where the agent struggled, read from a run's saved traces alone (no API calls)."""

# Why a ticket was escalated, as the agent loop records it in the trace, in readable words.
REASONS = {
    "tool_call_limit": "tool-call limit",
    "not_grounded": "not grounded",
    "agent_error": "agent error",
    "policy": "policy",
}


def report(traces: list[dict]) -> str:
    """The report for one run's traces, in ticket order: a line per ticket, then the flags."""
    lines, flags = [], []
    for n, trace in enumerate(traces, start=1):
        tool_calls = sum(1 for step in trace["steps"] if "tool" in step)
        retries = sum(1 for step in trace["steps"] if "correction" in step)
        tokens = sum(trace["usage"].values())
        line = f"Ticket {n}: {trace['answer']['status']}"
        if trace["reason"]:
            line += f" ({REASONS[trace['reason']]})"
        line += f"; tool calls {tool_calls}, retries {retries}, tokens {tokens:,}, cost ${trace['cost']:.4f}"
        lines.append(line)
        if trace["reason"] == "tool_call_limit":
            flags.append(f"Ticket {n}: hit the tool-call limit")
        if retries:
            flags.append(f"Ticket {n}: needed a grounding retry")
        for step in trace["steps"]:
            if step.get("tool") == "search_corpus" and not step["result"]["results"]:
                flags.append(f'Ticket {n}: search "{step["input"]["query"]}" found nothing')
    return "\n".join(lines + flags)
