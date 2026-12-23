# Enterprise Agent #2: Support triage agent

[![tests](https://github.com/yanyetang/enterprise-agent-support-triage/actions/workflows/tests.yml/badge.svg)](https://github.com/yanyetang/enterprise-agent-support-triage/actions/workflows/tests.yml)

A terminal-based Claude agent that triages customer support tickets for three products: HackerRank, Claude and Visa. For each ticket it decides whether to reply or escalate to a human, classifies the request type and product area, and writes a response grounded only in the local support corpus.

I'm building it as practice for the [HackerRank Orchestrate May 2026](https://github.com/interviewstreet/hackerrank-orchestrate-may26) challenge, "Support Agent".

**Status:** work in progress.

## Where to look

| Path | Contents |
| --- | --- |
| [`code/`](./code) | The agent. [`code/README.md`](./code/README.md) covers setup and running it. |
| [`docs/`](./docs) | Design notes and plans |
| [`problem_statement.md`](./problem_statement.md) | The original task and output contract |
| [`evalutation_criteria.md`](./evalutation_criteria.md) | How submissions are scored (file name as shipped by the challenge) |
| [`data/`](./data) | The support corpus: HackerRank, Claude and Visa help-center articles |
| [`support_tickets/`](./support_tickets) | Sample tickets with expected outputs, the tickets to triage, and the output file |

## Quick start

```bash
cd code && uv sync && cd ..
cp .env.example .env   # then add your ANTHROPIC_API_KEY
uv run --project code python code/main.py --sample   # sample tickets
uv run --project code python code/main.py            # all tickets -> support_tickets/output.csv
```

Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/).

## Output contract

| Column | Allowed values |
| --- | --- |
| `status` | `replied`, `escalated` |
| `product_area` | most relevant support category |
| `response` | user-facing answer grounded in the corpus |
| `justification` | concise explanation of the decision |
| `request_type` | `product_issue`, `feature_request`, `bug`, `invalid` |

## License

The MIT [LICENSE](./LICENSE) covers my files: `code/` and `docs/`. The challenge statement, evaluation criteria, `data/` and `support_tickets/` come from [interviewstreet/hackerrank-orchestrate-may26](https://github.com/interviewstreet/hackerrank-orchestrate-may26) and belong to HackerRank.
