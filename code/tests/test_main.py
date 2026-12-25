import csv
import json

import main
from tests.helpers import DATA_DIR, FakeClaude, reply, text

HEADER = ["issue", "subject", "company", "response", "product_area", "status", "request_type", "justification"]
TICKETS = [
    {"Issue": "I lost my card abroad.", "Subject": "Lost card", "Company": "Visa"},
    {"Issue": "How long do tests stay active?", "Subject": "Test expiry", "Company": "HackerRank"},
    {"Issue": "Can Claude read PDFs?", "Subject": "", "Company": "Claude"},
]


def answer(n):
    """A distinct final answer, so each row shows which reply it came from."""
    return {
        "status": "replied",
        "request_type": "product_issue",
        "product_area": "general_support",
        "response": f"Response {n}.",
        "justification": f"Justification {n}.",
        "sources": [],
    }


def project(tmp_path, tickets):
    """A project root with the real corpus and the given tickets file."""
    (tmp_path / "data").symlink_to(DATA_DIR)
    tickets_dir = tmp_path / "support_tickets"
    tickets_dir.mkdir()
    with open(tickets_dir / "support_tickets.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Issue", "Subject", "Company"])
        writer.writeheader()
        writer.writerows(tickets)
    return tmp_path


def test_full_run_writes_one_row_per_ticket_in_input_order(tmp_path):
    root = project(tmp_path, TICKETS)
    claude = FakeClaude([reply(text(json.dumps(answer(n)))) for n in (1, 2, 3)])

    main.main([], client=claude, root=root)

    output = root / "support_tickets" / "output.csv"
    assert output.is_file(), "no output.csv was written"
    with open(output, newline="") as f:
        rows = list(csv.reader(f))
    assert rows == [
        HEADER,
        ["I lost my card abroad.", "Lost card", "Visa", "Response 1.", "general_support", "replied", "product_issue", "Justification 1."],
        ["How long do tests stay active?", "Test expiry", "HackerRank", "Response 2.", "general_support", "replied", "product_issue", "Justification 2."],
        ["Can Claude read PDFs?", "", "Claude", "Response 3.", "general_support", "replied", "product_issue", "Justification 3."],
    ]
