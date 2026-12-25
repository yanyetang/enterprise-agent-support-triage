"""Entry point: run the support triage agent over a tickets CSV.

Usage (from the repository root):
    uv run --project code python code/main.py --sample   # sample tickets, scored against expected output
    uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
TICKETS_DIR = ROOT / "support_tickets"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Triage support tickets using the local support corpus.")
    parser.add_argument("--sample", action="store_true", help="run on sample_support_tickets.csv instead")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, client=None, root: Path = ROOT) -> None:
    """Triage every ticket in the tickets file and write one output row per ticket."""
    args = parse_args(argv)
    source = TICKETS_DIR / ("sample_support_tickets.csv" if args.sample else "support_tickets.csv")
    print(f"Corpus: {DATA_DIR}")
    print(f"Tickets: {source}")
    print("Agent not implemented yet.")


if __name__ == "__main__":
    main()
