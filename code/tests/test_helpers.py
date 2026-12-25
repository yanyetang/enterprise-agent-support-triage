import pytest

from tests.helpers import FakeClaude, reply, text


def test_fake_claude_rejects_an_argument_the_real_sdk_would_reject():
    claude = FakeClaude([reply(text("{}"))])

    with pytest.raises(TypeError, match="system_prompt"):
        claude.messages.create(
            model="claude-haiku-5-5", messages=[], max_tokens=100, system_prompt="Be brief."
        )

    assert claude.requests == []
    answer = claude.messages.create(
        model="claude-haiku-5-5", messages=[], max_tokens=100, system="Be brief."
    )
    assert answer.content[0].text == "{}"
