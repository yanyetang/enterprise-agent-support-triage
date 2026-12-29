"""The run report: where the agent struggled, read from a run's saved traces alone (no API calls)."""

# Why a ticket was escalated, as the agent loop records it in the trace, in readable words.
REASONS = {"tool_call_limit": "tool-call limit", "not_grounded": "not grounded"}


def report(traces: list[dict]) -> str:
    """The report for one run's traces, in ticket order: a line per ticket, then the flags."""
    lines, flags = [], []
    for n, trace in enumerate(traces, start=1):
        line = f"Ticket {n}: {trace['answer']['status']}"
        if trace["reason"]:
            line += f" ({REASONS[trace['reason']]})"
        lines.append(line)
        if trace["reason"] == "tool_call_limit":
            flags.append(f"Ticket {n}: hit the tool-call limit")
        if any("correction" in step for step in trace["steps"]):
            flags.append(f"Ticket {n}: needed a grounding retry")
    return "\n".join(lines + flags)
