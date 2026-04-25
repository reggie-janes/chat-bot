"""Compose web_search + web_fetch + a summariser LLM call to return a focused
answer drawn from multiple pages, instead of dumping raw page text into the
agent's message history.

The summariser uses the same `models.txt` fallback chain as the main agent
(`agent.client.MODELS`). If every model fails, the tool surfaces the error
along with the search-result snippets so the calling agent can still recover.
"""

import json
import sys

import openai

from tools.web_fetch.web_fetch import fetch
from tools.web_search.web_search import search


# Lazy accessors for agent symbols. Importing `agent.client` at module load
# time triggers a circular import: pytest / runtime can reach this module via
# `tools/__init__.py`, but `agent/__init__.py` imports `agent.loop` which
# imports `agent.run` which in turn imports `tools` — so `tools/__init__.py`
# is still mid-execution when we'd try to load `agent`. Wrapping the imports
# in functions defers them until `_summarise` actually runs.
def _get_models() -> list[str]:
    from agent.client import MODELS
    return MODELS


def _get_client():
    from agent.client import create_client
    return create_client()


def _format_err(err: Exception) -> str:
    from agent.errors import format_api_error
    return format_api_error(err)

_PER_SOURCE_CHARS = 15_000
_TRUNCATION_MARKER = "\n\n[...truncated...]"

_SUMMARISER_SYSTEM_PROMPT = (
    "You are a research assistant. The user will give you a question and the "
    "text of several web pages. Answer the question concisely using only "
    "information from the supplied pages. Cite source numbers inline like "
    "[1], [2] for any factual claim. If the pages do not contain enough "
    "information to answer, say so explicitly."
)


def _truncate_source(content: str) -> str:
    if len(content) <= _PER_SOURCE_CHARS:
        return content
    return content[:_PER_SOURCE_CHARS] + _TRUNCATION_MARKER


def _build_user_message(prompt: str, pages: list[dict]) -> str:
    parts = [f"Question: {prompt}", "", "Sources:", ""]
    for i, page in enumerate(pages, start=1):
        parts.append(f"[{i}] {page['title'] or '(no title)'} — {page['url']}")
        parts.append(_truncate_source(page["content"]))
        parts.append("")
    return "\n".join(parts)


def _summarise(prompt: str, pages: list[dict]) -> tuple[str | None, str | None, str | None]:
    """Call the summariser LLM with model fallback.

    Returns `(answer, model_used, error)`. On success `answer` and
    `model_used` are set and `error` is None. On total failure `answer` and
    `model_used` are None and `error` is a human-readable summary of why
    every model failed.
    """
    client = _get_client()
    models = _get_models()
    user_message = _build_user_message(prompt, pages)
    messages = [
        {"role": "system", "content": _SUMMARISER_SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    errors: list[str] = []
    for i, model in enumerate(models):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=messages,
                stream=False,
            )
            content = (resp.choices[0].message.content or "").strip()
            if not content:
                errors.append(f"{model}: empty response")
                next_model = models[i + 1] if i + 1 < len(models) else None
                if next_model:
                    print(
                        f"[web_research] {model}: empty response — switching to {next_model}",
                        file=sys.stderr,
                    )
                continue
            return content, model, None
        except openai.OpenAIError as e:
            msg = _format_err(e)
            errors.append(f"{model}: {msg}")
            next_model = models[i + 1] if i + 1 < len(models) else None
            if next_model:
                print(
                    f"[web_research] {model}: {msg} — switching to {next_model}",
                    file=sys.stderr,
                )

    return None, None, "; ".join(errors)


def research(query: str, prompt: str, n: int = 3) -> str:
    """Search, fetch the top results, and synthesise an answer to `prompt`."""
    if not query or not query.strip():
        return json.dumps({"error": "Query is required"})
    if not prompt or not prompt.strip():
        return json.dumps({"error": "Prompt is required"})
    if n < 1:
        n = 1
    if n > 5:
        n = 5

    print(f"[web_research] searching: {query}", file=sys.stderr)
    search_raw = search(query, max_results=n)
    search_data = json.loads(search_raw)
    if "error" in search_data:
        return search_raw

    results = search_data.get("results", [])
    if not results:
        return json.dumps({"error": "No search results"})

    pages: list[dict] = []
    sources_meta: list[dict] = [
        {"title": r.get("title"), "url": r.get("url"), "snippet": r.get("snippet")}
        for r in results
    ]
    for r in results:
        url = r.get("url")
        if not url:
            continue
        print(f"[web_research] fetching {url}", file=sys.stderr)
        fetched = json.loads(fetch(url))
        if "error" in fetched:
            print(
                f"[web_research] fetch failed: {url} ({fetched['error']})",
                file=sys.stderr,
            )
            continue
        pages.append(
            {
                "title": fetched.get("title") or r.get("title"),
                "url": fetched.get("url") or url,
                "content": fetched.get("content", ""),
            }
        )

    if not pages:
        return json.dumps(
            {"error": "All page fetches failed", "sources": sources_meta}
        )

    answer, model_used, summariser_error = _summarise(prompt, pages)
    if answer is None:
        print(
            "[web_research] all summariser models failed",
            file=sys.stderr,
        )
        return json.dumps(
            {
                "error": f"Summariser failed: {summariser_error}",
                "sources": sources_meta,
            }
        )

    print(
        f"[web_research] done ({len(pages)} sources, model={model_used})",
        file=sys.stderr,
    )
    return json.dumps(
        {
            "answer": answer,
            "sources": [{"title": p["title"], "url": p["url"]} for p in pages],
            "model": model_used,
        }
    )
