"""High-risk topics: tickets a person must handle, whatever Claude decided.

The one list of risky topics, each with why it is risky and the wordings that signal it.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RiskTopic:
    """Why a topic needs a person, and the phrases that signal it, matched as whole words, ignoring case."""

    reason: str
    phrases: tuple[str, ...]


# Topic name (named in the justification) -> why it is risky, and its phrases.
# Kept narrow on purpose: a lost or stolen card is answered by the articles, so "stolen" alone is not here.
HIGH_RISK_TOPICS: dict[str, RiskTopic] = {
    "identity theft": RiskTopic(
        reason="Someone using the customer's identity needs a person to verify them and secure their accounts.",
        phrases=("identity theft", "stole my identity", "identity has been stolen", "identity was stolen"),
    ),
    "account takeover": RiskTopic(
        reason="A hacked or compromised account needs a person to lock it and confirm who owns it.",
        phrases=("hack", "hacked", "account was compromised", "account has been compromised"),
    ),
}


def high_risk_topic(ticket: dict) -> str:
    """The first high-risk topic whose phrase appears in the ticket's subject or issue, or "" if none does."""
    text = f"{ticket['subject']}\n{ticket['issue']}"
    for topic, risk in HIGH_RISK_TOPICS.items():
        for phrase in risk.phrases:
            # \b marks a word edge, so "hack" matches "was hack," but not "HackerRank".
            if re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE):
                return topic
    return ""
