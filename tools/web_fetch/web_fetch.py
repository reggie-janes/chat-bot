import json

import httpx
import trafilatura

_TIMEOUT_S = 15.0
_MAX_BYTES = 5_000_000
_MAX_OUTPUT_CHARS = 50_000
_USER_AGENT = "todo-agent-web-fetch/0.1"


def fetch(url: str) -> str:
    """Fetch a URL and return its main-body content as Markdown.

    All failures — bad input, timeouts, HTTP and network errors, pages with no
    extractable content — are returned as `{"error": "..."}` JSON. This
    function never raises, so the agent loop can forward the result straight
    back to the model.
    """
    if not url or not url.strip():
        return json.dumps({"error": "URL is required"})
    if not url.startswith(("http://", "https://")):
        return json.dumps({"error": "URL must start with http:// or https://"})

    try:
        with httpx.Client(
            timeout=_TIMEOUT_S,
            follow_redirects=True,
            headers={"User-Agent": _USER_AGENT},
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            html = resp.content[:_MAX_BYTES]
            final_url = str(resp.url)
    except httpx.TimeoutException:
        return json.dumps({"error": "Fetch timed out"})
    except httpx.HTTPStatusError as e:
        return json.dumps({"error": f"HTTP {e.response.status_code}"})
    except httpx.HTTPError as e:
        return json.dumps({"error": f"Network error: {type(e).__name__}"})

    if content_type and not (content_type.startswith("text/") or "html" in content_type or "xml" in content_type):
        return json.dumps({"error": f"Unsupported content type: {content_type} (web_fetch only handles HTML pages)"})

    content = trafilatura.extract(
        html,
        output_format="markdown",
        include_links=True,
        include_tables=True,
    )
    if not content:
        return json.dumps({"error": "Could not extract readable content"})

    metadata = trafilatura.extract_metadata(html)
    title = metadata.title if metadata else None

    if len(content) > _MAX_OUTPUT_CHARS:
        content = content[:_MAX_OUTPUT_CHARS] + "\n\n[...truncated...]"

    return json.dumps({"url": final_url, "title": title, "content": content})
