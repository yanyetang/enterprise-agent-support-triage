"""The corpus location and small builders shared by the tests."""

import copy
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

from anthropic.resources.messages import Messages

from agent.corpus import Article

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def article(path, title="Untitled", body="", section="General"):
    """An Article whose company is the first folder of path."""
    return Article(path=path, company=path.split("/")[0], title=title, section=section, body=body)


def paths(results):
    """The paths of search results, in order."""
    return [result.path for result in results]


def tool_call(name, tool_input, call_id):
    """A block in which Claude asks to run a tool."""
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=tool_input)


def text(content):
    """A block of text from Claude, such as the final JSON answer."""
    return SimpleNamespace(type="text", text=content)


def thinking():
    """A thinking block, as models that think by default put before their text or tools."""
    return SimpleNamespace(type="thinking", thinking="", signature="sig")


def usage(input_tokens=0, output_tokens=0, cache_creation_input_tokens=0, cache_read_input_tokens=0):
    """The token counts a reply reports, as in its usage field."""
    return SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_creation_input_tokens=cache_creation_input_tokens,
        cache_read_input_tokens=cache_read_input_tokens,
    )


def reply(*blocks, usage_=None):
    """One reply from Claude; it stops for tools when it asked for one. usage_ is the usage it reports."""
    asked_for_tool = any(block.type == "tool_use" for block in blocks)
    return SimpleNamespace(
        content=list(blocks),
        stop_reason="tool_use" if asked_for_tool else "end_turn",
        usage=usage_ or usage(),
    )


def read_then_answer(path, answer, usage_=None):
    """Claude reads the article at path, then gives answer as its final JSON; usage_ is the answer's usage."""
    return [
        reply(tool_call("read_article", {"path": path}, "call_read")),
        reply(text(json.dumps(answer)), usage_=usage_),
    ]


def stopped(stop_reason, *blocks):
    """A reply that ended for another reason, such as refusal or max_tokens."""
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason, usage=usage())


class FakeClaude:
    """Stands in for anthropic.Anthropic(): plays back scripted replies, records requests.

    A scripted exception is raised instead of returned, as the SDK raises API errors.
    """

    def __init__(self, replies):
        self._replies = list(replies)
        self.requests = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **request):
        # Bind to the real SDK's signature, so an argument it would reject fails here too.
        inspect.signature(Messages.create).bind(None, **request)
        self.requests.append(copy.deepcopy(request))
        if not self._replies:
            raise AssertionError(f"Claude was called {len(self.requests)} times; the script has fewer replies")
        scripted = self._replies.pop(0)
        if isinstance(scripted, Exception):
            raise scripted
        return scripted


def first_request(claude):
    """The first request our loop sent Claude."""
    return claude.requests[0]


def first_message(claude):
    """The first message our loop sent Claude: the fenced ticket."""
    return first_request(claude)["messages"][0]["content"]


def system_prompt(claude):
    """The system prompt's text sent with the first request, whether sent as a string or as text blocks; "" if none."""
    system = first_request(claude).get("system", "")
    if isinstance(system, str):
        return system
    return "".join(block["text"] for block in system)


def tool_results(request):
    """Every tool result our loop had sent Claude by the time of this request, in order."""
    return [
        block
        for message in request["messages"]
        if message["role"] == "user" and isinstance(message["content"], list)
        for block in message["content"]
    ]


def last_tool_result(request):
    """The tool result our loop sent at the end of a recorded request."""
    return request["messages"][-1]["content"][0]


def follow_ups(request):
    """The text messages our loop had sent Claude after the ticket, such as correction requests.

    Tool results are left out; a message sent as a list of text blocks counts as its joined text.
    """
    texts = []
    for message in request["messages"][1:]:
        if message["role"] != "user":
            continue
        content = message["content"]
        if isinstance(content, str):
            texts.append(content)
        elif all(block.get("type") == "text" for block in content):
            texts.append("".join(block["text"] for block in content))
    return texts
