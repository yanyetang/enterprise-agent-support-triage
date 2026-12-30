# Support triage agent: code

A terminal agent that triages support tickets for HackerRank, Claude and Visa, answering only from the help-center
articles in `data/`. The full design, with the alternatives considered, is in [docs/design.md](../docs/design.md); the
measured results are in [docs/first-run.md](../docs/first-run.md).

## How it works

One ticket at a time, in `agent/triage.py`:

1. **A fresh conversation per ticket.** The ticket goes to Claude Haiku 5.5 fenced in `<ticket>` tags, as data, never
   as instructions. The system prompt (`agent/prompt.py`) holds the escalation policy and the request-type
   definitions, in our own words; no sample ticket appears in it.
2. **Retrieval as tools, in our own loop.** Claude calls four read-only tools: `search_corpus` (BM25 keyword search,
   written by hand in `agent/search.py`, over the 770 articles), `list_sections`, `list_articles` and `read_article`
   (`agent/corpus_tools.py`). The loop runs each tool call and sends the result back, at most 8 tool calls a ticket;
   past that the ticket is escalated.
3. **A structured answer.** Claude's final reply must match a JSON schema (`agent/schema.py`): status, request type,
   response, justification and the paths of the articles it used. The API enforces the schema, so the fields and
   their allowed values cannot be invented.
4. **Checks in Python.** Every cited article must have been opened, and a reply (other than an invalid request) must
   cite at least one; if not, Claude gets one correction, then the ticket is escalated. A refusal or an unexpected
   stop becomes an escalation labelled as an agent error.
5. **The product area is set by code,** from the folder of the first cited article, so the same sources always give
   the same area.

**Escalation.** Claude decides from the written policy: escalate when only staff can act (refunds, score changes,
access without an admin, billing for a specific order), for a platform-wide outage, or when no article answers the
customer's main question. An unstated detail, such as a recommendation, is no reason to escalate. Harmful,
unrelated and chit-chat messages are replied to as `invalid`. Python escalates whatever it cannot trust: an
ungrounded answer, the tool-call limit, an API error.

**Prompt caching.** The instructions and tool definitions are cached once for every ticket, and each request is
cached for the ticket's next one, which cut a sample run's cost by 45%.

## Determinism

Claude Haiku 5.5 does not accept sampling settings such as `temperature`, so a run cannot be seeded, and the model
can decide a borderline ticket differently from run to run. What is fixed: dependencies are pinned in `uv.lock`,
search is plain BM25 with no randomness, the product area comes from code, and the checks are code. Every run saves
a trace per ticket (each tool call, the answer, tokens and cost) so any answer can be traced back to the articles
it read. Prompt changes were judged over repeated runs, not one.

## Results

On the 10 sample tickets, status and request type match the human answers on 10 of 10 on every run since the
escalation fix, and product area on 6 to 7 of 10. All 13 edge cases pass. The 29 tickets in
`support_tickets/output.csv` cost $0.04 on Haiku 5.5, with no agent errors. Claude Opus 5.5 scored the same on the
sample at 36 times the cost, so Haiku stays.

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
about $0.013 on Claude Haiku 5.5; see [docs/first-run.md](../docs/first-run.md).

## Edge cases

Thirteen hand-written tickets (`edge_cases.json`: hidden instructions, harmful requests, outages, refunds only staff
can give) are run through the agent and checked property by property (status, request type, sources, no leaked
instructions). It calls the API, about $0.015 a run:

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
grounding retry, single-source reply, empty or weak search), then each ticket's reworded queries. It ends with the
signals of under-escalation (replying when a person should take the ticket) for the whole run: articles cited by three
or more tickets, then the share of tickets that needed a grounding retry, escalations by reason, and the share of
replies resting on a single article.
Runs saved before the report existed have no escalation reason; the command stops and says to run the agent again.

## Test

```bash
cd code && uv run pytest
```

Coverage (CI does this on every push: the table is on the run's page, the HTML report is attached as `coverage-html`):

```bash
cd code && uv run coverage run -m pytest -q && uv run coverage html   # then open code/htmlcov/index.html
```
