# Web Research

Composes [`web_search`](../web_search/README.md) + [`web_fetch`](../web_fetch/README.md) + a summariser LLM call to return a focused answer drawn from multiple pages, instead of dumping raw page text into the agent's message history.

## Tool

**Name:** `web_research` (OpenAI) / `web_research_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | string | yes | Search query, e.g. `"latest Python release notes"`. |
| `prompt` | string | yes | Specific question or instruction the summariser should answer using the fetched pages. |
| `n` | integer | no | Number of top search results to fetch and summarise. Default 3, min 1, max 5. |

**Returns:** JSON string with:

```
{
  "answer":  "<summariser response, citing sources [1], [2], …>",
  "sources": [{"title": ..., "url": ...}, ...],
  "model":   "<which summariser model answered>"
}
```

On failure the tool always returns JSON, never raises — see *Failure modes* below.

## Examples

```
web_research(
  query="python 3.14 release notes",
  prompt="List the headline features in Python 3.14 with one-line descriptions.",
  n=3,
)
-> {"answer": "Python 3.14 ships with ... [1] ... [2] ...",
    "sources": [{"title": "What's New In Python 3.14", "url": "https://docs.python.org/..."}, ...],
    "model": "google/gemini-2.0-flash-exp:free"}
```

## How it works

1. Calls `web_search(query, max_results=n)` (which has its own provider fallback chain — Tavily → Brave → DuckDuckGo).
2. For each result, calls `web_fetch(url)` to pull the main-body Markdown. Pages that fail to fetch are skipped, not retried.
3. Builds a `Question + numbered sources` prompt and sends it to the summariser. The summariser is a separate LLM call using the `models/summarize.txt` fallback chain (`agent.client.SUMMARIZE_MODELS`) — distinct from the main agent's chat models, since tool calling is not required for summarisation.
4. Walks the summariser fallback chain on rate-limit / quota / 5xx / empty-content responses, just like the main agent loop. Each switch is logged to **stderr** with `[web_research] <model>: <reason> — switching to <next>`.
5. On total summariser failure the tool surfaces the per-model error along with the original search-result snippets, so the calling agent can still reason about the topic.

## Visibility

Like `web_search`, every step is logged to **stderr** so the user running the agent can see what happened without it leaking into the model's context:

```
[web_research] searching: python 3.14 release notes
[web_research] fetching https://docs.python.org/...
[web_research] fetching https://realpython.com/...
[web_research] done (3 sources, model=google/gemini-2.0-flash-exp:free)
```

## When to use this vs. `web_search` + `web_fetch`

- **Prefer `web_research`** for multi-page synthesis where you'd otherwise read the full text of several pages — the agent only sees a summary, which keeps the context window small.
- **Prefer `web_search` + `web_fetch`** when you need raw page text or want fine-grained control over which pages get read.

`web_research` is slower (multiple network calls plus an internal summariser LLM call) but produces a much smaller payload.

## Failure modes

All failures are returned as `{"error": "..."}` JSON with extra context where useful:

| Error | Cause |
|-------|-------|
| `"Query is required"` | Empty or whitespace-only `query`. |
| `"Prompt is required"` | Empty or whitespace-only `prompt`. |
| `"No search results"` | Search returned an empty list. |
| `"All page fetches failed"` (with `sources`) | Search succeeded but every page fetch errored. The original search snippets are returned in `sources`. |
| `"Summariser failed: <details>"` (with `sources`) | Every model in `models/summarize.txt` failed. Per-model errors are concatenated into `details`; original search snippets are returned in `sources`. |
| Any underlying `web_search` error | Surfaced as-is when search fails before pages are fetched. |

## Files

- `web_research.py` — `research(query, prompt, n)` and the summariser-fallback orchestration.
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch()`.
- `web_research_test.py` — pytest cases (mocks `web_search`, `web_fetch`, and the OpenAI client — no real network calls).

## Dependencies

- [`openai`](https://github.com/openai/openai-python) for the summariser call (against OpenRouter).
- The sibling [`web_search`](../web_search/) and [`web_fetch`](../web_fetch/) tools.
