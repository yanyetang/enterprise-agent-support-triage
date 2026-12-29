"""Entry point: run the support triage agent over a tickets CSV.

Usage (from the repository root):
    uv run --project code python code/main.py --sample   # sample tickets -> code/runs/sample_output.csv
    uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from agent.corpus import load_corpus
from agent.corpus_tools import Corpus
from agent.schema import REQUEST_TYPES, STATUSES
from agent.search import SearchIndex
from agent.triage import is_agent_error, triage_ticket

ROOT = Path(__file__).resolve().parent.parent
MODEL = "claude-haiku-5-5"
HEADER = [
    "issue",
    "subject",
    "company",
    "response",
    "product_area",
    "status",
    "request_type",
    "justification",
]
NO_KEY = (
    "ANTHROPIC_API_KEY is not set. Export it in your shell, "
    "or copy .env.example to .env in the repository root and put your key there."
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Triage support tickets using the local support corpus.")
    parser.add_argument(
        "--sample",
        action="store_true",
        help="run on sample_support_tickets.csv instead",
    )
    parser.add_argument(
        "--max-cost",
        type=float,
        default=1.0,
        help="stop the run, writing no output, once spending reaches this many US dollars (default: 1)",
    )
    return parser.parse_args(argv)


def read_tickets(path: Path) -> list[dict]:
    """The tickets in file order, with the lowercase keys triage_ticket expects."""
    with open(path, newline="") as f:
        return [
            {
                "issue": row["Issue"],
                "subject": row["Subject"],
                "company": row["Company"],
            }
            for row in csv.DictReader(f)
        ]


def write_rows(path: Path, rows: list[dict]) -> None:
    """Write the template's header, then one row per ticket; extra keys such as sources are left out."""
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _bad_field(row: dict, areas: list[str]) -> str | None:
    """The first field of a row that may not be written, or None if the row is valid."""
    allowed = {
        "status": STATUSES,
        "request_type": REQUEST_TYPES,
        "product_area": set(areas),
    }
    for field, values in allowed.items():
        if row[field] not in values:
            return field
    for field in ("response", "justification"):
        if not row[field].strip():
            return field
    return None


def validate_rows(rows: list[dict], areas: list[str]) -> None:
    """Stop the run, before anything is written, if any row has a value the output may not hold."""
    for n, row in enumerate(rows, start=1):
        field = _bad_field(row, areas)
        if field:
            sys.exit(f"row {n}: invalid {field} {row[field]!r}; nothing was written")


def make_client(root: Path) -> anthropic.Anthropic:
    """The Claude client, using the API key in the environment or root/.env; stop the run otherwise."""
    load_dotenv(root / ".env")
    if not (key := os.environ.get("ANTHROPIC_API_KEY")):
        sys.exit(NO_KEY)
    return anthropic.Anthropic(api_key=key)


def new_trace_folder(root: Path) -> Path:
    """A folder for this run's traces, named by its start time, under code/traces (which git ignores)."""
    base = root / "code" / "traces" / datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    # A run started in the same second as an earlier one gets -2, -3, ... instead of overwriting its traces.
    folder, n = base, 2
    while folder.exists():
        folder, n = base.with_name(f"{base.name}-{n}"), n + 1
    folder.mkdir(parents=True)
    return folder


def write_trace(folder: Path, n: int, trace: dict) -> None:
    """Save one ticket's trace as ticket-NN.json, numbered in input order."""
    text = json.dumps(trace, indent=2, ensure_ascii=False)
    (folder / f"ticket-{n:02d}.json").write_text(text, encoding="utf-8")


def run_tickets(
    tickets: list[dict], client, corpus: Corpus, index: SearchIndex, trace_folder: Path, max_cost: float
) -> tuple[list[dict], int, float, bool]:
    """Triage each ticket in order, saving its trace.

    Returns the output rows, total tokens, total cost, and whether spending reached
    max_cost; once it does, no further ticket is sent.
    """
    rows, tokens, cost = [], 0, 0.0
    for n, ticket in enumerate(tickets, start=1):
        answer, trace = triage_ticket(ticket, client, corpus, index, MODEL)
        write_trace(trace_folder, n, trace)
        rows.append({**ticket, **answer})
        tokens += sum(trace["usage"].values())
        cost += trace["cost"]
        if cost >= max_cost:
            return rows, tokens, cost, True
    return rows, tokens, cost, False


def main(argv: list[str] | None = None, client=None, root: Path = ROOT) -> None:
    """Triage every ticket in the tickets file and write one output row per ticket."""
    args = parse_args(argv)
    if args.sample:
        source = root / "support_tickets" / "sample_support_tickets.csv"
        destination = root / "code" / "runs" / "sample_output.csv"
    else:
        source = root / "support_tickets" / "support_tickets.csv"
        destination = root / "support_tickets" / "output.csv"
    client = client or make_client(root)
    articles = load_corpus(root / "data")
    corpus, index = Corpus(articles), SearchIndex(articles)
    trace_folder = new_trace_folder(root)
    tickets = read_tickets(source)
    rows, tokens, cost, budget_reached = run_tickets(tickets, client, corpus, index, trace_folder, args.max_cost)
    print(f"Total: {tokens:,} tokens, ${cost:.4f}; traces in {trace_folder}")
    if budget_reached:
        sys.exit(
            f"Stopped: the budget of ${args.max_cost:.4f} was reached after {len(rows)} tickets; no output was written."
        )
    validate_rows(rows, corpus.product_areas)
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_rows(destination, rows)
    errors = sum(1 for row in rows if is_agent_error(row))
    print(f"Wrote {destination}: {errors} of {len(rows)} tickets ended in an agent error.")


if __name__ == "__main__":
    main()
