"""Entry point: run the support triage agent over a tickets CSV.

Usage (from the repository root):
    uv run --project code python code/main.py --sample   # sample tickets, scored against expected output
    uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
"""

import argparse
import csv
from pathlib import Path

import anthropic

from agent.corpus import load_corpus
from agent.corpus_tools import Corpus
from agent.search import SearchIndex
from agent.triage import triage_ticket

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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Triage support tickets using the local support corpus."
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="run on sample_support_tickets.csv instead",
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


def main(argv: list[str] | None = None, client=None, root: Path = ROOT) -> None:
    """Triage every ticket in the tickets file and write one output row per ticket."""
    args = parse_args(argv)
    if args.sample:
        source = root / "support_tickets" / "sample_support_tickets.csv"
        destination = root / "code" / "runs" / "sample_output.csv"
    else:
        source = root / "support_tickets" / "support_tickets.csv"
        destination = root / "support_tickets" / "output.csv"
    client = client or anthropic.Anthropic()
    articles = load_corpus(root / "data")
    corpus, index = Corpus(articles), SearchIndex(articles)
    rows = [
        ticket | triage_ticket(ticket, client, corpus, index, MODEL)
        for ticket in read_tickets(source)
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_rows(destination, rows)


if __name__ == "__main__":
    main()
