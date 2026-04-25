# Web Fetch

MCP server that downloads a URL and returns its main-body content as Markdown. Page chrome (nav, ads, footers, sidebars) is stripped via [trafilatura](https://trafilatura.readthedocs.io/).

## Tool

**Name:** `web_fetch` (OpenAI) / `web_fetch_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `url` | string | yes | Absolute URL starting with `http://` or `https://`. |

**Returns:** JSON string with `url` (final URL after redirects), `title`, and `content` (Markdown). On failure: `{"error": "..."}`.

## Examples

```
web_fetch("https://example.com/")
-> {"url": "https://example.com/",
    "title": "Example Domain",
    "content": "# Example Domain\n\nThis domain is for use in illustrative examples..."}

web_fetch("ftp://example.com/")
-> {"error": "URL must start with http:// or https://"}
```

## How it works

1. `httpx.Client` GETs the URL with a 15-second timeout, follows redirects, sets a `User-Agent` header.
2. The response body is capped at 5 MB before being passed to trafilatura.
3. `trafilatura.extract(..., output_format="markdown")` strips boilerplate and returns the main body.
4. `trafilatura.extract_metadata(...)` pulls the page title.
5. Output `content` is truncated to 50 000 characters with a `[...truncated...]` marker.

## Failure modes

All failures are returned as `{"error": "..."}` JSON — the tool never raises:

| Error | Cause |
|-------|-------|
| `"URL is required"` | Empty or whitespace-only `url`. |
| `"URL must start with http:// or https://"` | Wrong scheme, e.g. `ftp://`, `file://`, `mailto:`. |
| `"Fetch timed out"` | Request took longer than 15 seconds. |
| `"HTTP <code>"` | Non-2xx response (e.g. 404, 503). |
| `"Network error: <ExceptionName>"` | DNS failure, TLS error, connection reset, etc. |
| `"Could not extract readable content"` | Page had no extractable body (empty page, JS-only SPA, or paywall). |

The constants `_TIMEOUT_S`, `_MAX_BYTES`, and `_MAX_OUTPUT_CHARS` live at the top of `web_fetch.py`.

## Files

- `web_fetch.py` — `fetch(url)` and the HTTP / extraction logic.
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch()`.
- `web_fetch_test.py` — pytest cases (mocks `httpx` — no real network calls).

## Dependencies

- [`httpx`](https://www.python-httpx.org/) for the HTTP client.
- [`trafilatura`](https://trafilatura.readthedocs.io/) for HTML → Markdown main-body extraction.
