# Design

Decisions about how the support triage agent works and why. Each section records the options considered and the choice.

## 1. Retrieval: how the agent finds articles

**Decision:** keyword search (BM25) plus browsing by section, as four read-only tools that Claude calls in an agent loop.

| Tool | Returns |
| --- | --- |
| `search_corpus(query, company)` | Top 5 articles: title, path, section, snippet |
| `list_sections(company)` | Section names with article counts |
| `list_articles(company, section)` | All article titles and paths in one section |
| `read_article(path)` | The full article |

**What the corpus looks like:**

- Every article (770 in total) starts with YAML frontmatter that holds `title`, `breadcrumbs` and `source_url`.
- The shipped HackerRank `index.md` lists only 394 of 437 articles. The Claude and Visa indexes are complete.
- Ticket wording often appears in article bodies but not in titles. For example, "inactivity" appears in 0 titles and 6 bodies.
- Articles are short (median about 5 KB), so the agent reads whole articles and nothing is split into chunks.

**Options considered:**

- *Browse the shipped index only.* Rejected: it misses the 43 unlisted HackerRank articles and answers that sit in article bodies.
- *Embedding (vector) search.* Rejected for now: it adds a model and an index that 770 short articles do not need. It is the upgrade path if wording mismatches turn out to be common.
- *Generated table of contents in every prompt.* Rejected: about 15k tokens repeated per ticket.

**How it works:**

- The table of contents and the BM25 index are built in memory at startup from frontmatter. The shipped `index.md` files are ignored and `data/` is never modified. Building takes about 0.2 s for the whole corpus, once per run.
- Sections come from the first two breadcrumbs. Visa articles have no breadcrumbs, so they are grouped by folder.
- Search results include each article's section, so Claude can browse neighbouring articles when a hit is close but not exact. When a search misses, Claude rewords the query and searches again.
