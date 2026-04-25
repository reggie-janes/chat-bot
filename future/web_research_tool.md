# Status: implemented (was deferred)

The `web_research` tool described in this note was implemented in
`tools/web_research/`. It follows Shape B from the original design: a separate
tool that composes `web_search` + `web_fetch` and runs an internal
summariser LLM call against the same `models.txt` fallback chain used by the
main agent.

## What's still deferred

- **`(url, prompt)` answer caching** — pages don't change minute-to-minute,
  but caching adds invalidation rules and a storage location that we don't
  need yet. Revisit if usage grows.
- **Separate cheaper-model list for the summariser** — currently the
  summariser reuses `agent.client.MODELS`. A dedicated `summariser_models.txt`
  would let us prefer smaller/faster models for this internal call without
  affecting the main reasoning loop. Worth doing if the summariser becomes a
  latency bottleneck or if we want to point it at a different provider.
- **Smarter per-source truncation** — `_PER_SOURCE_CHARS = 15_000` is a hard
  cap. A future variant could keep the most relevant chunks (BM25 against the
  prompt, or a small embed-and-rank step) instead of head-truncating.

Original design rationale for keeping `web_fetch` and `web_search` pure
(rather than adding a `prompt=` argument to `web_fetch`) is preserved in the
implementation: those two tools remain unchanged.
