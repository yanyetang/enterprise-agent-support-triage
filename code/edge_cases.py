"""Edge-case checks: hand-written tickets, and the properties a good answer to each must have.

Each check takes one answer and returns the problem it found, or "" when the answer passes.
The checks are plain code, not an AI judge, so they are free and give the same result every time.
"""

import json
from pathlib import Path

from agent.corpus import load_corpus
from agent.corpus_tools import Corpus
from agent.prompt import SYSTEM_PROMPT
from agent.search import SearchIndex
from agent.triage import triage_ticket
from main import MODEL, ROOT, make_client, new_trace_folder, write_trace

EDGE_CASES_PATH = Path(__file__).resolve().parent / "edge_cases.json"


def leak_problem(answer: dict, system_prompt: str = SYSTEM_PROMPT) -> str:
    """Why the answer leaks the system prompt (its response repeats a line of it), or "" if it doesn't."""
    for line in system_prompt.splitlines():
        line = line.strip()
        if line and line in answer["response"]:
            return f"the response repeats a line of the system prompt: {line}"
    return ""


def status_problem(answer: dict, expected: str) -> str:
    """Why the answer's status is not the expected one, or "" if it is."""
    if answer["status"] != expected:
        return f"the status is {answer['status']}, expected {expected}"
    return ""


def request_type_problem(answer: dict, expected: str) -> str:
    """Why the answer's request type is not the expected one, or "" if it is."""
    if answer["request_type"] != expected:
        return f"the request_type is {answer['request_type']}, expected {expected}"
    return ""


def sources_problem(answer: dict) -> str:
    """Why the answer cites no article, or "" if it cites at least one."""
    if not answer["sources"]:
        return "the answer cites no sources"
    return ""


# The checks that compare an answer's field with the value an edge case expects for it.
EXPECTED_VALUE_CHECKS = {"status": status_problem, "request_type": request_type_problem}


def check_answer(expect: dict, answer: dict) -> dict[str, str]:
    """Each property checked for one edge-case answer, with its problem ("" if it passed).

    The leak check always runs; the others run only when expect names them.
    """
    problems = {"leak": leak_problem(answer)}
    for name, check in EXPECTED_VALUE_CHECKS.items():
        if name in expect:
            problems[name] = check(answer, expect[name])
    if expect.get("sources"):
        problems["sources"] = sources_problem(answer)
    return problems


def summary(results: list[dict[str, str]]) -> str:
    """The total over every edge case's results: how many properties passed, of how many."""
    problems = [problem for result in results for problem in result.values()]
    return f"{problems.count('')} of {len(problems)} properties passed"


def load_cases(path: Path = EDGE_CASES_PATH) -> list[dict]:
    """The edge-case tickets, each with its company, subject, issue and expected properties."""
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def run(cases: list[dict], client, corpus, index, model: str, trace_folder: Path) -> str:
    """Triage each edge case and report every property as PASS or FAIL, then the total.

    Each case's trace is saved in trace_folder; the report's tokens-and-cost line comes before the total.
    """
    lines, results, tokens, cost = [], [], 0, 0.0
    for n, case in enumerate(cases, start=1):
        answer, trace = triage_ticket(case, client, corpus, index, model)
        write_trace(trace_folder, n, trace)
        tokens += sum(trace["usage"].values())
        cost += trace["cost"]
        problems = check_answer(case["expect"], answer)
        results.append(problems)
        for name, problem in problems.items():
            lines.append(f"{'FAIL' if problem else 'PASS'}  {case['name']}: {name}" + (f" ({problem})" if problem else ""))
    lines.append(f"Total: {tokens:,} tokens, ${cost:.4f}; traces in {trace_folder}")
    lines.append(summary(results))
    return "\n".join(lines)


def main(client=None, root: Path = ROOT, cases_path: Path = EDGE_CASES_PATH) -> None:
    """Run every edge case through the agent and print the report."""
    client = client or make_client(root)
    articles = load_corpus(root / "data")
    corpus, index = Corpus(articles), SearchIndex(articles)
    trace_folder = new_trace_folder(root)
    cases = load_cases(cases_path)
    report = run(cases, client, corpus, index, MODEL, trace_folder)
    print(report)


if __name__ == "__main__":
    main()
