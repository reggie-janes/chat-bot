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

_ALL_PROVIDERS: list[SearchProvider] = [
    TavilyProvider(),
    BraveProvider(),
    DuckDuckGoProvider(),
]


def _select_configured() -> list[SearchProvider]:
    return [p for p in _ALL_PROVIDERS if p.is_configured()]


# Built once at import. Providers without credentials are dropped here and
# never tried at call time.
_PROVIDERS: list[SearchProvider] = _select_configured()


def search(query: str, max_results: int = 5) -> str:
    """Search the web, trying configured providers in order until one succeeds.

    The active provider list is fixed at import time: providers that aren't
    configured (e.g. missing API key) are silently filtered out then. Each
    fallback step among the remaining providers prints a short line to stderr
    so the user running the agent can see which provider served the request.
    """
    if not query or not query.strip():
        return json.dumps({"error": "Query is required"})
    if max_results < 1:
        max_results = 1

    if not _PROVIDERS:
        return json.dumps({"error": "No search providers configured"})

    errors: list[str] = []
    for provider in _PROVIDERS:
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
