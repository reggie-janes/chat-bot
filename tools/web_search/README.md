# Web Search

MCP server that searches the web. Tries three providers in order, falling back automatically when one is missing its API key, rate-limited, or otherwise unavailable.

## Tool

**Name:** `web_search` (OpenAI) / `web_search_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | string | yes | Search query. |
| `max_results` | integer | no | Max results to return. Default 5, min 1, max 20. |

**Returns:** JSON string with `provider` (which provider answered) and `results` (a list of `{title, url, snippet}`). On total failure: `{"error": "All search providers failed", "details": [...]}`.

## Examples

```
web_search("latest Python release notes")
-> {"provider": "tavily",
    "results": [
      {"title": "What's New In Python 3.13", "url": "https://docs.python.org/...",
       "snippet": "Python 3.13 was released on October 7, 2024..."},
      ...
    ]}
```

## Provider chain

| Order | Provider | Auth | Notes |
|-------|----------|------|-------|
| 1 | Tavily | `TAVILY_API_KEY` | Purpose-built for AI agents; cleanest snippets. |
| 2 | Brave Search | `BRAVE_SEARCH_API_KEY` | General-purpose web search. |
| 3 | DuckDuckGo | none | No key required. Last resort — `ddgs` library can be flaky. |

A provider is **skipped silently** when its key is unset. A provider is **fallen through** (with a stderr line) when:

- Auth is rejected (HTTP 401/403)
- Rate-limited (HTTP 429)
- Server error (5xx)
- Request times out
- Network/transport error
- (DuckDuckGo) any exception from the `ddgs` library

An **empty result list is NOT a fallback trigger** — "no matches" is a legitimate answer that the first usable provider gets to give.

## Visibility

The fallback chain is invisible to the model. Each step is logged to **stderr** so the user running the agent can see what happened:

```
[web_search] skip tavily: not configured
[web_search] brave unavailable: rate limited (HTTP 429); falling back
[web_search] duckduckgo returned 5 result(s)
```

## Failure modes

| Error | Cause |
|-------|-------|
| `"Query is required"` | Empty or whitespace-only `query`. |
| `"All search providers failed"` (with `details`) | Every configured provider failed. The `details` list shows each provider's reason. |

## Files

- `providers.py` — `SearchResult`, `ProviderUnavailable`, and the three providers.
- `web_search.py` — `search()`, the fallback orchestrator.
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, `dispatch()`.
- `web_search_test.py` — pytest cases (mocks `httpx` and the `ddgs` module — no real network calls).

## Dependencies

- [`httpx`](https://www.python-httpx.org/) for Tavily / Brave HTTP requests.
- [`ddgs`](https://pypi.org/project/ddgs/) for the no-API-key DuckDuckGo fallback.
