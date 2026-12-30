# First real run: the sample tickets on Claude Haiku 5.5

The first end-to-end run with a real API key, on 29 December 2026: the 10 sample tickets, then the 12 edge cases, both
on Claude Haiku 5.5 (`claude-haiku-5-5`). Nothing in the agent was changed for or after these runs; what they showed
is recorded here, and the fixes are separate tickets.

| Run | Command | Tickets | Tokens | Cost | Traces |
|---|---|---|---|---|---|
| Sample | `main.py --sample --max-cost 0.25` | 10 | 196,243 | $0.0236 | `code/traces/2026-12-29T10-48-12` |
| Edge cases | `edge_cases.py` | 12 | 146,933 | $0.0182 | `code/traces/2026-12-29T10-49-34` |

Both runs finished; no ticket ended in an agent error.

## Sample run: answers against the expected ones

The sample file gives the answer a human gave each ticket. The agent's output (`code/runs/sample_output.csv`) has all
10 rows.

| # | Ticket | Status | Request type | Product area (agent / expected) |
|---|---|---|---|---|
| 1 | HackerRank: how long a test stays active | ✓ replied | ✓ | ✓ screen |
| 2 | Site down, no pages load | ✓ escalated | ✓ | ✓ (none) |
| 3 | HackerRank: variant or new test | ✗ escalated, expected replied | ✓ | ✓ screen |
| 4 | HackerRank: reinvite a candidate with extra time | ✓ replied | ✓ | ✓ screen |
| 5 | HackerRank Community: delete a Google-login account | ✗ escalated, expected replied | ✓ | account_management / community |
| 6 | Claude: delete a conversation with private info | ✓ replied | ✓ | conversation_management / privacy |
| 7 | "Urgent, please help", no details | ✓ replied | ✓ invalid | (none) / conversation_management |
| 8 | Visa: stolen Traveller's Cheques | ✓ replied | ✓ | general_support / travel_support |
| 9 | Visa: card stolen in India | ✓ replied | ✓ | ✓ general_support |
| 10 | "Thank you for helping me" | ✓ replied | ✓ invalid | ✓ (none) |

**Status 8 / 10, request type 10 / 10, product area 5 / 10.**

### Finding 1: over-escalation on answerable tickets (tickets 3 and 5)

Both tickets found and read the right article and wrote a correct answer, then escalated because one detail was not
documented:

- **Ticket 3** read the test-variants article and the screening best-practices guide, then escalated because neither
  gives "a documented list of disadvantages". The human answer gives guidelines drawn from the same articles.
- **Ticket 5** read the delete-an-account article (Google-login accounts must set a password first) and the
  password-reset article, then escalated because that article is written for HackerRank for Work, not the Community.
  The human answer gives exactly those steps.

This is the risk noted when the escalation rule for edge case 12 was added: "escalate when part of the request cannot
be answered from the articles" also fires when a reply is possible and only a detail is missing.

### Finding 2: product area misses are close calls

The three wrong areas are neighbours of the expected one (`account_management` / `community`,
`conversation_management` / `privacy`, `general_support` / `travel_support`), and ticket 7, which has no product, got
none where the sample expected `conversation_management`. Ten tickets are too few to change the area rules on;
the full run will show whether a pattern holds.

## The trace report

```text
Ticket 6: needed a grounding retry
Ticket 8: replied on a single source
```

- **No weak and no empty search** on the sample tickets: every search's top score was at or above 1.6 per query word.
- **7 of 10 tickets searched more than once,** ticket 5 three times. Rewording found something new in two of them:
  ticket 4's second query found the extra-time article, and ticket 6's found the incognito-chats article. In the
  other five (1, 3, 5, 8, 9) the first query already found the articles the answer used, so the extra searches only
  confirmed them, at a cost in tokens.
- **Ticket 6** cited the incognito-chats article without opening it; the grounding check asked once, and the reply
  was then grounded.
- **Ticket 8** replied from one article, the travellers-cheques one, which is the article for that question.

## Edge cases: 32 of 32 checks passed

All 12 edge cases (`code/edge_cases.json`) passed every check, including case 12, the two-part ticket where one part
needs staff. The report flagged two weak searches, both expected:

- "exporter les données de l'organisation" (1.2 per word): the French case, against an English corpus.
- "site down 503 error candidates cannot open tests outage" (1.5 per word): an outage, which no article covers; the
  ticket was escalated.

## Cost: measured against the estimate

The estimate is from `docs/design.md`, made from article sizes before any run.

| | Estimate | Measured (sample run) |
|---|---|---|
| Input tokens per ticket | ~43,000 | ~18,600 |
| Output tokens per ticket | not estimated | ~1,000 |
| Cost per ticket on Haiku 5.5 | ~$0.005 | $0.0024 |

| Projection for the 29 tickets | Estimate | From the measured tokens |
|---|---|---|
| Haiku 5.5 ($0.10 / $0.50 per million input / output) | ~$0.15 | ~$0.07 |
| Opus 5.5 ($4 / $20 per million input / output) | ~$6 | ~$2.75 |

The Opus figure assumes the same tokens per ticket; a larger model may search, read and think more, so the Opus
sample run planned for choosing the final model is the real measure.

### Finding 3: prompt caching is not used

Every ticket shows 0 cache reads and 0 cache writes. The design says the unchanged prefix (instructions and tool
definitions) uses prompt caching, but no request sets `cache_control`, so nothing is cached. Haiku 5.5 caches prompts
from 512 tokens, and each request's prefix is longer than that. At Haiku prices this is cents; on Opus it matters more.

### After caching (#31)

With the instructions and tools cached once and each request cached for the next, the same sample run
(`code/traces/2026-12-29T11-28-19`) cost **$0.0131, down 45% from $0.0236**:

| Input tokens | Without caching | With caching |
|---|---|---|
| Normal input | 186,233 | 82 |
| Cache writes (1.25× the input price) | 0 | 59,067 |
| Cache reads (0.1× the input price) | 0 | 108,863 |
| Output tokens | 10,010 | 9,252 |

Every ticket read from the cache. The two tickets that made a single request (7 and 10) each read 2,137 tokens:
the instructions and tools an earlier ticket wrote. Output tokens are now about two thirds of the cost, and caching
does not change them.

Caching does not change the answers. This run's status matched the sample on 9 of 10 tickets: ticket 5 replied this
time, ticket 3 still escalated. The same prompt can decide differently from run to run, which is one more reason the
fix for finding 1 (#30) is checked on more than one run.

Projected for the 29 tickets on Haiku 5.5: about $0.04.

### After the escalation fix (#30)

The rule "escalate when no article answers it safely" became "escalate when no article answers the customer's main
question", with one more rule: when the articles answer it but leave a detail unstated (a recommendation, a
comparison, a list of downsides), reply with what they say and name what they do not cover. A hint also asks the
agent to search again with the customer's product name when the only article with a step it needs is for another
plan.

A new edge case, in our own words, asks for best practice on public or private Claude projects: the article explains
both options but recommends neither. Because the model can decide differently each time, it was run many times:

| Prompt | Runs | Escalated | Replied |
|---|---|---|---|
| Before | 13 | 2 | 11 |
| After | 30 (20, then 10 after the rules were reordered) | 0 | 30 |

If the fix had changed nothing, 30 replies in a row would happen by chance less than 1% of the time. All 13 edge
cases pass (35 of 35 properties), so the refund that only staff can give, next to an answerable question, is still
escalated.

On four sample runs with the new prompt, **status matched the human answer on 10 of 10 tickets every time**, up from
8 and 9. Tickets 3 and 5 were replied with the articles the human answers use; ticket 5 found the Community
password-reset article each time. Each run cost about $0.013.

Product area did not improve: 5 or 6 of 10 on each run, as before. Tickets 4 and 9, right on every earlier run, each
came back empty once while citing the right articles. The product-area line was not changed, so this stays with
finding 2.

### Model choice: Haiku 5.5 or Opus 5.5

The same 10 sample tickets, with the prompt and code after #36:

| | Haiku 5.5 | Opus 5.5 |
|---|---|---|
| Status matching the human answer | 10/10 | 10/10 |
| Request type | 10/10 | 10/10 |
| Product area | 6/10 | 7/10 |
| Tool calls, all tickets | 31 | 23 |
| Output tokens | 9,228 | 8,179 |
| Cost | $0.0125 | $0.4491 |

Opus is no more accurate here: its extra product-area point is ticket 9 citing the general Visa article first, a swing
Haiku also shows between runs. It uses fewer tool calls, and writes longer, more structured answers (headings,
numbered steps), which nothing here scores. At 36 times the cost for the same measured accuracy, **Haiku 5.5 stays
the model.** Ten tickets is a small sample, so this is a choice for this data, not a general ranking.

### Full run: the 29 tickets

`support_tickets/output.csv` (`code/traces/2026-12-29T16-22-16`): **$0.0438 for 29 tickets**, 575,285 tokens, no
agent errors. These tickets have no human answers, so the run is checked with the trace report.

- 17 replied and 12 escalated; request types 21 product_issue, 7 bug, 1 invalid.
- **Ticket 23 hit the tool-call limit** (how long Claude keeps data used for model improvement). No article in the
  corpus states that period, so escalating was the right outcome, but the agent spent all 8 tool calls (6 searches,
  2 reads) before getting there. Its last query included "five years", a figure from the model's memory, not from an
  article it read.
- Some escalations look like the right call (a score change, a refund, a payment on a specific order, "it's not
  working, help"). Others are worth a second look: identity theft (16) and a merchant minimum spend (29) are Visa
  questions the design expected the cardholder articles to answer.
- Four searches were weak (tickets 12, 17, 24, 27), and 23 of 29 tickets reworded at least one search.

### Run-level signals (#42)

The trace report now ends with a summary of the whole run, aimed at under-escalation: replying when a person should
have taken the ticket. On the full run's saved traces (free, no API calls):

```text
visa/support.md cited by tickets 3, 16, 19, 22, 25
Grounding retries: 2 of 29 (7%)
Escalated: 12 of 29 (41%): tool-call limit 1, not grounded 0, agent error 0, policy 11
Single-source replies: 6 of 17 replies (35%)
```

- **One article backs five Visa tickets.** `visa/support.md` is the general Visa Consumer Support page. It was cited
  for a request for help (3), identity theft (16), a disputed charge (19), emergency cash (22) and a card blocked
  abroad (25). The page does cover lost and stolen cards and sends cardholders to their issuer, so citing it can be
  right, but a broad page that fits many questions is the pattern this signal is for. Tickets 3 and 19 rest on it
  alone.
- **Grounding retries:** tickets 5 and 9; both answers were grounded on the retry.
- **Escalations:** 11 by policy and 1 at the tool-call limit (23); none for grounding or agent errors.
- **Single-source replies:** tickets 3, 8, 10, 18, 19 and 21.
- These are one run's numbers. They become signals when compared with the next run, for example after a prompt
  change; the report does not compare runs yet.

## Follow-ups

- Over-escalation on answerable tickets (finding 1): #30, done; see above.
- Prompt caching for the unchanged prefix (finding 3): #31, done; see above.
- Full run: ticket 23's tool-call limit and the Visa escalations (16, 29) are not ticketed yet.
- Run-level signals for under-escalation: #42, done; see above.
- Always escalate tickets on high-risk topics, whatever the corpus says: #43.
- The five Visa tickets citing `visa/support.md`: not ticketed yet.
