"""Triage one ticket: Claude works through it with the corpus tools until it answers.

The loop is ours: call Claude, run each tool it asks for, send the result back,
and repeat until it gives the final answer, or the tool-call limit is reached.
"""

from agent.corpus_tools import Corpus
from agent.search import SearchIndex


def triage_ticket(
    ticket: dict, client, corpus: Corpus, index: SearchIndex, model: str
) -> dict:
    """The six-field answer for one ticket: status, request type, area, response, justification, sources."""
    return {}
