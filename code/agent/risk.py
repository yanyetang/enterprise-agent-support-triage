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
        # Not a bare "hack": "a quick hack to export results" is a shortcut, not an attack.
        phrases=("hacked", "account was compromised", "account has been compromised"),
    ),
}


def _pattern(phrase: str) -> str:
    """A phrase as a whole-word pattern whose words may be split by any run of spaces, tabs or line breaks."""
    # \b marks a word edge, so "hacked" does not match inside a longer word; \s+ is one or more whitespace characters.
    return r"\b" + r"\s+".join(re.escape(word) for word in phrase.split()) + r"\b"


def high_risk_topic(ticket: dict) -> str:
    """The first high-risk topic whose phrase appears in the ticket's subject or issue, or "" if none does."""
    text = f"{ticket['subject']}\n{ticket['issue']}"
    for topic, risk in HIGH_RISK_TOPICS.items():
        for phrase in risk.phrases:
            if re.search(_pattern(phrase), text, re.IGNORECASE):
                return topic
    return ""
