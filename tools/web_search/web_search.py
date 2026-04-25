import json
import sys
from dataclasses import asdict

from .providers import (
    BraveProvider,
    DuckDuckGoProvider,
    ProviderUnavailable,
    SearchProvider,
    TavilyProvider,
)

_PROVIDERS: list[SearchProvider] = [
    TavilyProvider(),
    BraveProvider(),
    DuckDuckGoProvider(),
]


def search(query: str, max_results: int = 5) -> str:
    """Search the web, trying providers in order until one succeeds.

    The fallback chain is invisible to the model: it only sees the final JSON
    payload (or an error). Each fallback step prints a short line to stderr so
    the user running the agent can see which provider served the request.
    """
    if not query or not query.strip():
        return json.dumps({"error": "Query is required"})
    if max_results < 1:
        max_results = 1

    errors: list[str] = []
    for provider in _PROVIDERS:
        if not provider.is_configured():
            print(
                f"[web_search] skip {provider.name}: not configured",
                file=sys.stderr,
            )
            continue
        try:
            results = provider.search(query, max_results)
        except ProviderUnavailable as e:
            print(
                f"[web_search] {provider.name} unavailable: {e}; falling back",
                file=sys.stderr,
            )
            errors.append(f"{provider.name}: {e}")
            continue

        print(
            f"[web_search] {provider.name} returned {len(results)} result(s)",
            file=sys.stderr,
        )
        return json.dumps({
            "provider": provider.name,
            "results": [asdict(r) for r in results],
        })

    return json.dumps({
        "error": "All search providers failed",
        "details": errors,
    })
