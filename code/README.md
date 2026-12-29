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

## Report

Where the agent struggled in a run, read from its saved traces (no API calls):

```bash
uv run --project code python code/report.py                              # newest run in code/traces/
uv run --project code python code/report.py code/traces/<run-folder>     # a given run
```

One line per ticket (status, escalation reason, tool calls, retries, tokens, cost), then flags (tool-call limit,
grounding retry, single-source reply, empty or weak search), then each ticket's reworded queries.
Runs saved before the report existed have no escalation reason; the command stops and says to run the agent again.

## Test

```bash
cd code && uv run pytest
```

Coverage (CI does this on every push: the table is on the run's page, the HTML report is attached as `coverage-html`):

```bash
cd code && uv run coverage run -m pytest -q && uv run coverage html   # then open code/htmlcov/index.html
```
