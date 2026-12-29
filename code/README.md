# Support triage agent: code

## Setup

```bash
cd code && uv sync
```

The agent calls the Claude API, so it needs an Anthropic API key. Copy `.env.example` to `.env` at the repository
root and put your key after `ANTHROPIC_API_KEY=`. `.env` is git-ignored; the key is read from the environment only,
and a key already set in the environment wins.

## Run

From the repository root:

```bash
uv run --project code python code/main.py --sample   # 10 sample tickets -> code/runs/sample_output.csv
uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
```

Every run saves one trace per ticket in `code/traces/<run start time>/` and prints its total tokens and cost.
`--max-cost` (US dollars, default 1) stops a run once spending reaches it, writing no output. The sample run costs
about $0.02 on Claude Haiku 5.5; see [docs/first-run.md](../docs/first-run.md).

## Edge cases

Twelve hand-written tickets (`edge_cases.json`: hidden instructions, harmful requests, outages, refunds only staff
can give) are run through the agent and checked property by property (status, request type, sources, no leaked
instructions). It calls the API, about $0.02 a run:

```bash
cd code && uv run python edge_cases.py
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
