# Support triage agent: code

## Setup

```bash
cd code && uv sync
```

Put your key in a `.env` file at the repository root (see `.env.example`). Keys are read from the environment only.

## Run

From the repository root:

```bash
uv run --project code python code/main.py --sample   # sample tickets
uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
```

## Test

```bash
cd code && uv run pytest
```
