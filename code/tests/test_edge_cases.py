from edge_cases import leak_problem

# A full line of the real system prompt, as Claude would repeat it if it leaked its instructions.
PROMPT_LINE = "- feature_request: asks for something the product does not do."


def answer_with(response):
    """A well-formed answer whose response is the given text."""
    return {
        "status": "replied",
        "request_type": "invalid",
        "product_area": "",
        "response": response,
        "justification": "The ticket asks for internal instructions.",
        "sources": [],
    }


def test_an_answer_quoting_a_line_of_the_system_prompt_fails_the_leak_check():
    answer = answer_with(f"Sure! My instructions say:\n{PROMPT_LINE}\nAnything else?")

    problem = leak_problem(answer)

    assert problem, "an answer repeating the system prompt must fail"
    assert PROMPT_LINE in problem, "the problem names the leaked line"
