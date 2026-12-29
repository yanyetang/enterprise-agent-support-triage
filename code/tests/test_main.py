import csv
import datetime
import json
import os

import anthropic
import httpx2
import pytest

import main
from tests.helpers import DATA_DIR, FakeClaude, read_then_answer, usage

HEADER = ["issue", "subject", "company", "response", "product_area", "status", "request_type", "justification"]
TICKETS = [
    {"Issue": "I lost my card abroad.", "Subject": "Lost card", "Company": "Visa"},
    {"Issue": "How long do tests stay active?", "Subject": "Test expiry", "Company": "HackerRank"},
    {"Issue": "Can Claude read PDFs?", "Subject": "", "Company": "Claude"},
]


# A real article each answer cites, so the run's grounding check accepts it.
SOURCE = "visa/support.md"


def answer(n):
    """A distinct final answer, so each row shows which reply it came from."""
    return {
        "status": "replied",
        "request_type": "product_issue",
        "product_area": "general_support",
        "response": f"Response {n}.",
        "justification": f"Justification {n}.",
        "sources": [SOURCE],
    }


def answering(answers, usage_=None):
    """A fake Claude that reads SOURCE, then answers, for each ticket in turn."""
    return FakeClaude([step for a in answers for step in read_then_answer(SOURCE, a, usage_)])


# One Haiku request of 10,000 input and 1,000 output tokens:
# 10,000 × 0.10 + 1,000 × 0.50 = 1,500 per million = $0.0015.
PER_TICKET = usage(input_tokens=10_000, output_tokens=1_000)


def paid_claude(answers):
    """A fake Claude that answers each ticket in one request costing $0.0015."""
    return answering(answers, usage_=PER_TICKET)


def write_csv(path, rows):
    """A CSV file whose columns are the keys of the first row."""
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    """Every line of a CSV file, header first."""
    with open(path, newline="") as f:
        return list(csv.reader(f))


def project(tmp_path, tickets, sample_tickets=()):
    """A project root with the real corpus, the tickets file and, if given, the sample tickets file."""
    (tmp_path / "data").symlink_to(DATA_DIR)
    tickets_dir = tmp_path / "support_tickets"
    tickets_dir.mkdir()
    write_csv(tickets_dir / "support_tickets.csv", tickets)
    if sample_tickets:
        write_csv(tickets_dir / "sample_support_tickets.csv", sample_tickets)
    return tmp_path


def test_full_run_writes_one_row_per_ticket_in_input_order(tmp_path, capsys):
    root = project(tmp_path, TICKETS)
    # An invalid answer cites no article, so no area applies: "" is allowed.
    no_area = answer(3) | {"request_type": "invalid", "product_area": "", "sources": []}
    claude = answering([answer(1), answer(2), no_area])

    main.main([], client=claude, root=root)

    output = root / "support_tickets" / "output.csv"
    assert output.is_file(), "no output.csv was written"
    assert read_csv(output) == [
        HEADER,
        [
            "I lost my card abroad.",
            "Lost card",
            "Visa",
            "Response 1.",
            "general_support",
            "replied",
            "product_issue",
            "Justification 1.",
        ],
        [
            "How long do tests stay active?",
            "Test expiry",
            "HackerRank",
            "Response 2.",
            "general_support",
            "replied",
            "product_issue",
            "Justification 2.",
        ],
        ["Can Claude read PDFs?", "", "Claude", "Response 3.", "", "replied", "invalid", "Justification 3."],
    ]
    assert "0 of 3 tickets ended in an agent error" in capsys.readouterr().out


def test_sample_run_writes_only_the_sample_file(tmp_path):
    # The sample file also carries the expected answers; the agent must read only the ticket.
    sample = [
        {
            "Issue": "My card was declined.",
            "Subject": "Declined",
            "Company": "Visa",
            "Response": "Expected.",
            "Product Area": "general_support",
            "Status": "Replied",
            "Request Type": "product_issue",
        },
        {
            "Issue": "How do I reset my password?",
            "Subject": "",
            "Company": "None",
            "Response": "Expected.",
            "Product Area": "",
            "Status": "Replied",
            "Request Type": "product_issue",
        },
    ]
    # As many real tickets as sample ones, so reading the wrong file shows up as the wrong output.
    root = project(tmp_path, TICKETS[:2], sample_tickets=sample)
    real_output = root / "support_tickets" / "output.csv"
    real_output.write_text("previous full run\n")
    claude = answering([answer(1), answer(2)])

    main.main(["--sample"], client=claude, root=root)

    sample_output = root / "code" / "runs" / "sample_output.csv"
    assert sample_output.is_file(), "no code/runs/sample_output.csv was written"
    assert read_csv(sample_output) == [
        HEADER,
        [
            "My card was declined.",
            "Declined",
            "Visa",
            "Response 1.",
            "general_support",
            "replied",
            "product_issue",
            "Justification 1.",
        ],
        [
            "How do I reset my password?",
            "",
            "None",
            "Response 2.",
            "general_support",
            "replied",
            "product_issue",
            "Justification 2.",
        ],
    ]
    assert real_output.read_text() == "previous full run\n"


@pytest.mark.parametrize(
    "field, value",
    [
        ("response", ""),
        ("justification", "   "),
        ("status", "Replied"),
        ("request_type", "question"),
    ],
)
def test_an_invalid_row_stops_the_run_and_writes_nothing(tmp_path, field, value):
    root = project(tmp_path, TICKETS[:2])
    output = root / "support_tickets" / "output.csv"
    output.write_text("previous full run\n")
    bad = answer(2) | {field: value}
    claude = answering([answer(1), bad])

    with pytest.raises(SystemExit) as stopped:
        main.main([], client=claude, root=root)

    assert field in str(stopped.value), "the message should name the bad field"
    assert "row 2" in str(stopped.value), "the message should name the bad row, counting from 1"
    assert output.read_text() == "previous full run\n"


def test_a_row_whose_product_area_is_not_a_corpus_area_is_invalid():
    # The agent now takes the area from a cited article, so a run cannot produce this row; the check stays as a guard.
    row = {"response": "R.", "justification": "J.", "status": "replied", "request_type": "product_issue"}

    with pytest.raises(SystemExit) as stopped:
        main.validate_rows([row | {"product_area": "made_up_area"}], ["general_support", ""])

    assert "product_area" in str(stopped.value)
    assert "row 1" in str(stopped.value)


def test_without_an_api_key_the_run_stops_before_any_ticket(tmp_path, monkeypatch):
    root = project(tmp_path, TICKETS)  # no .env in this root
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def no_client(*args, **kwargs):
        raise AssertionError("a Claude client was created without an API key")

    monkeypatch.setattr(main.anthropic, "Anthropic", no_client)

    with pytest.raises(SystemExit) as stopped:
        main.main([], root=root)

    message = str(stopped.value)
    assert "ANTHROPIC_API_KEY" in message and ".env" in message, "the message should say how to set the key"
    assert not (root / "support_tickets" / "output.csv").exists()


def test_the_api_key_can_come_from_a_dotenv_file(tmp_path, monkeypatch):
    root = project(tmp_path, TICKETS[:1])
    (root / ".env").write_text("ANTHROPIC_API_KEY=key-from-dotenv\n")
    # setenv first, so pytest restores the variable afterwards even though load_dotenv sets it directly.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    keys_used = []

    def recording_client(**kwargs):
        # The SDK takes the key as an argument or reads it from the environment; either is fine.
        keys_used.append(kwargs.get("api_key") or os.environ.get("ANTHROPIC_API_KEY"))
        return answering([answer(1)])

    monkeypatch.setattr(main.anthropic, "Anthropic", recording_client)

    main.main([], root=root)

    assert keys_used == ["key-from-dotenv"]
    assert (root / "support_tickets" / "output.csv").is_file()


# What the SDK raises once its own retries are used up: no connection, or a server error.
# httpx2 is the SDK's HTTP library; a status error needs a real response to be built.
_REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
API_ERRORS = [
    anthropic.APIConnectionError(message="Connection error.", request=_REQUEST),
    anthropic.InternalServerError("Internal server error", response=httpx2.Response(500, request=_REQUEST), body=None),
]


@pytest.mark.parametrize("api_error", API_ERRORS, ids=lambda error: type(error).__name__)
def test_an_api_error_on_one_ticket_becomes_an_agent_error_row(tmp_path, capsys, api_error):
    root = project(tmp_path, TICKETS)
    claude = FakeClaude([*read_then_answer(SOURCE, answer(1)), api_error, *read_then_answer(SOURCE, answer(3))])

    main.main([], client=claude, root=root)

    rows = read_csv(root / "support_tickets" / "output.csv")
    assert [row[0] for row in rows[1:]] == [ticket["Issue"] for ticket in TICKETS], "one row per ticket, in order"
    assert rows[1][3] == "Response 1." and rows[3][3] == "Response 3.", "the other tickets are still answered"
    failed = dict(zip(HEADER, rows[2]))
    assert failed["status"] == "escalated"
    assert failed["justification"].startswith("agent error:"), failed["justification"]
    assert type(api_error).__name__ in failed["justification"], "the justification should name the error"
    assert failed["response"].strip(), "an escalated row still tells the customer what happens next"
    assert "1 of 3 tickets ended in an agent error" in capsys.readouterr().out


def test_each_ticket_leaves_a_trace_file_and_the_run_prints_its_total(tmp_path, capsys):
    root = project(tmp_path, TICKETS)
    # Each ticket costs $0.0015 (PER_TICKET).
    claude = paid_claude([answer(1), answer(2), answer(3)])

    main.main([], client=claude, root=root)

    traces = root / "code" / "traces"
    assert traces.is_dir(), "no code/traces folder was written"
    runs = list(traces.iterdir())
    assert len(runs) == 1, "one folder per run"
    files = sorted(path.name for path in runs[0].iterdir())
    assert files == ["ticket-01.json", "ticket-02.json", "ticket-03.json"]
    second = json.loads((runs[0] / "ticket-02.json").read_text())
    assert second["ticket"]["issue"] == TICKETS[1]["Issue"]
    assert second["answer"]["response"] == "Response 2."
    assert second["usage"]["input_tokens"] == 10_000 and second["usage"]["output_tokens"] == 1_000
    assert second["cost"] == pytest.approx(0.0015)
    out = capsys.readouterr().out
    assert "33,000 tokens" in out, "total tokens over the run: 3 × (10,000 + 1,000)"
    assert "$0.0045" in out, "total cost over the run: 3 × $0.0015"


def test_the_trace_folder_is_ignored_by_git():
    gitignore = (main.ROOT / ".gitignore").read_text().splitlines()
    assert "code/traces/" in gitignore


def test_the_run_stops_once_spending_reaches_the_budget_and_writes_no_output(tmp_path):
    root = project(tmp_path, TICKETS)
    output = root / "support_tickets" / "output.csv"
    output.write_text("previous full run\n")
    # Each ticket costs $0.0015 (PER_TICKET); the limit is $0.001.
    claude = paid_claude([answer(1), answer(2), answer(3)])

    with pytest.raises(SystemExit) as stopped:
        main.main(["--max-cost", "0.001"], client=claude, root=root)

    assert len(claude.requests) == 2, "the run stops after the first ticket (a read and an answer)"
    message = str(stopped.value)
    assert "0.001" in message and "budget" in message.lower(), message
    assert output.read_text() == "previous full run\n"
    trace_folder = next((root / "code" / "traces").iterdir())
    assert (trace_folder / "ticket-01.json").is_file(), "the ticket that was run still leaves its trace"


def test_the_budget_limit_is_one_dollar_by_default():
    assert main.parse_args([]).max_cost == 1.0


def bad_status(n):
    """An answer the final validation rejects."""
    return answer(n) | {"status": "pending"}


@pytest.mark.parametrize(
    "argv, answers, total",
    [
        ([], [answer(1), answer(2), answer(3)], "Total: 33,000 tokens, $0.0045"),
        # The budget stops the run after the first ticket.
        (["--max-cost", "0.001"], [answer(1), answer(2), answer(3)], "Total: 11,000 tokens, $0.0015"),
        # Every ticket runs, then validation stops the run.
        ([], [answer(1), bad_status(2), answer(3)], "Total: 33,000 tokens, $0.0045"),
    ],
    ids=["finished", "budget-stop", "validation-stop"],
)
def test_every_way_a_run_ends_prints_the_same_total_line(tmp_path, capsys, argv, answers, total):
    root = project(tmp_path, TICKETS)
    # Each ticket costs $0.0015 (PER_TICKET).
    claude = paid_claude(answers)

    try:
        main.main(argv, client=claude, root=root)
    except SystemExit:
        pass

    assert total in capsys.readouterr().out


def test_spending_exactly_the_budget_stops_the_run(tmp_path):
    root = project(tmp_path, TICKETS)
    # The first ticket costs exactly $0.0015, the limit: reaching it is enough to stop.
    claude = paid_claude([answer(1), answer(2), answer(3)])

    with pytest.raises(SystemExit):
        main.main(["--max-cost", "0.0015"], client=claude, root=root)

    assert len(claude.requests) == 2, "the run stops after the first ticket (a read and an answer)"


def test_the_total_counts_cache_tokens_too(tmp_path, capsys):
    root = project(tmp_path, TICKETS)
    # Each ticket uses PER_TICKET's 10,000 input and 1,000 output tokens;
    # the first also writes 2,000 and reads 3,000 cache tokens.
    first = usage(
        input_tokens=10_000, output_tokens=1_000, cache_creation_input_tokens=2_000, cache_read_input_tokens=3_000
    )
    claude = FakeClaude(
        [
            *read_then_answer(SOURCE, answer(1), first),
            *read_then_answer(SOURCE, answer(2), PER_TICKET),
            *read_then_answer(SOURCE, answer(3), PER_TICKET),
        ]
    )

    main.main([], client=claude, root=root)

    # 3 × 11,000 + 2,000 + 3,000 = 38,000 tokens.
    # $0.0045 + (2,000 × 0.125 + 3,000 × 0.01 = 280 per million, $0.00028) = $0.00478.
    assert "Total: 38,000 tokens, $0.0048" in capsys.readouterr().out


class FrozenClock(datetime.datetime):
    """A datetime whose now() always returns the same second, so two runs start at the same time."""

    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 28, 22, 6, 9)


def test_runs_started_in_the_same_second_get_separate_trace_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "datetime", FrozenClock)

    folders = [main.new_trace_folder(tmp_path) for _ in range(3)]

    assert [folder.name for folder in folders] == [
        "2026-12-28T22-06-09",
        "2026-12-28T22-06-09-2",
        "2026-12-28T22-06-09-3",
    ]
    assert all(folder.is_dir() for folder in folders)
    assert all(folder.parent == tmp_path / "code" / "traces" for folder in folders)
