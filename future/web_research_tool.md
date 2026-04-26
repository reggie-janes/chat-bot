# Status: implemented (was deferred)

The `web_research` tool described in this note was implemented in
`tools/web_research/`. It follows Shape B from the original design: a separate
tool that composes `web_search` + `web_fetch` and runs an internal
summariser LLM call against its own `models/summarize.txt` fallback chain
(`agent.client.SUMMARIZE_MODELS`), separate from the main agent's chat models.

## What's still deferred

- **`(url, prompt)` answer caching** — pages don't change minute-to-minute,
  but caching adds invalidation rules and a storage location that we don't
  need yet. Revisit if usage grows.
- **Smarter per-source truncation** — `_PER_SOURCE_CHARS = 15_000` is a hard
  cap. A future variant could keep the most relevant chunks (BM25 against the
  prompt, or a small embed-and-rank step) instead of head-truncating.

Original design rationale for keeping `web_fetch` and `web_search` pure
(rather than adding a `prompt=` argument to `web_fetch`) is preserved in the
implementation: those two tools remain unchanged.
