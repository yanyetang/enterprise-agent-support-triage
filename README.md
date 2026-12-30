# Enterprise Agent #2: Support triage agent

[![tests](https://github.com/yanyetang/enterprise-agent-support-triage/actions/workflows/tests.yml/badge.svg)](https://github.com/yanyetang/enterprise-agent-support-triage/actions/workflows/tests.yml)

A tool-using Claude agent that triages customer support tickets for three products: HackerRank, Claude and Visa. For each ticket it decides whether to reply or escalate to a human, classifies the request type and product area, and writes a response grounded only in a local corpus of 774 help-center articles. Code checks every answer before it is written.

I built it as a practice run of the [HackerRank Orchestrate May 2026](https://github.com/interviewstreet/hackerrank-orchestrate-may26) challenge, "Support Agent", after the contest closed, then submitted it and defended it in the challenge's AI judge interview.

**Results:** on the 10 sample tickets the agent matches every expected status and request type, and the product area on 6 to 7 of 10. All 13 edge cases pass: hidden instructions in English and French, harmful requests, out-of-scope questions, outages, and requests only staff can handle. A run of the 29 tickets on Claude Haiku 5.5 costs $0.044, with 17 replied, 12 escalated and no agent errors.

## How it works

- **Agentic RAG: retrieval as tools, in its own loop.** Instead of one fixed lookup, Claude decides what to search and read, calling four read-only tools over the corpus: BM25 keyword search and browsing by section, up to 8 calls a ticket. There is no vector index: for 774 short articles, keyword search plus rewording and browsing is enough, and it is deterministic.
- **Code checks every answer.** Answers follow a fixed JSON schema. Every cited article must have been opened during the ticket, or Claude gets one chance to fix the answer before the ticket escalates. Code, not Claude, sets the product area from the first cited article. Refusals, API errors and the tool-call limit end in an escalation, never a guess.
- **Some topics always go to a person.** Tickets about identity theft or a hacked account are escalated by code, whatever Claude decided and even when an article seems to answer them. The list is narrow on purpose: lost and stolen cards are answered by the articles, so they are not on it.
- **A report watches for under-escalation.** From saved traces, with no API calls, it flags weak searches and grounding retries for each ticket. For the whole run, it lists articles that many tickets cite, escalations by reason and the share of single-source replies. This came from the AI judge's feedback.

## Where to look

| Path | Contents |
| --- | --- |
| [`code/`](./code) | The agent, its tools, the edge cases and the run report. [`code/README.md`](./code/README.md) covers setup, running, determinism and results. |
| [`docs/`](./docs) | The design ([`design.md`](./docs/design.md)) and a record of each real run and what it changed ([`first-run.md`](./docs/first-run.md)) |
| [`problem_statement.md`](./problem_statement.md) | The original task and output contract |
| [`evalutation_criteria.md`](./evalutation_criteria.md) | How submissions are scored (file name as shipped by the challenge) |

## Quick start

```bash
cd code && uv sync && cd ..
cp .env.example .env   # then add your ANTHROPIC_API_KEY
uv run --project code python code/main.py --sample   # 10 sample tickets
uv run --project code python code/main.py            # 29 tickets -> support_tickets/output.csv
```

Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/). Details are in [`code/README.md`](./code/README.md).

## Dataset

| File or folder | Contents |
| --- | --- |
| [`data/hackerrank/`](./data/hackerrank) | 438 HackerRank help-center articles |
| [`data/claude/`](./data/claude) | 322 Claude help-center articles |
| [`data/visa/`](./data/visa) | 14 Visa support pages |
| [`sample_support_tickets.csv`](./support_tickets/sample_support_tickets.csv) | 10 sample tickets with expected outputs |
| [`support_tickets.csv`](./support_tickets/support_tickets.csv) | The 29 tickets to triage |
| [`output.csv`](./support_tickets/output.csv) | The agent's answers to the 29 tickets |

## License

The MIT [LICENSE](./LICENSE) covers my files: `code/` and `docs/`. The challenge statement, evaluation criteria, `data/` and `support_tickets/` come from [interviewstreet/hackerrank-orchestrate-may26](https://github.com/interviewstreet/hackerrank-orchestrate-may26) and belong to HackerRank.
