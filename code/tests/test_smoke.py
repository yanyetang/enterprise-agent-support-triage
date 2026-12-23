from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_challenge_files_present():
    assert (ROOT / "data").is_dir()
    assert (ROOT / "support_tickets" / "support_tickets.csv").is_file()
    assert (ROOT / "support_tickets" / "sample_support_tickets.csv").is_file()
