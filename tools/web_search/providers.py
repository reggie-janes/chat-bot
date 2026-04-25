"""Search providers for web_search.

Each provider implements a small contract: `name`, `is_configured()`, and
`search(query, max_results)`. On any condition that should trigger fallback
(missing dependency, auth failure, rate limit, server error, network error)
the provider raises `ProviderUnavailable`. Empty result lists are NOT a
fallback trigger — "no matches" is a legitimate answer.
"""

import os
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


class ProviderUnavailable(Exception):
    """Raised when a provider should be skipped so the next one can try."""


class SearchProvider(Protocol):
    name: str

    def is_configured(self) -> bool: ...
    def search(self, query: str, max_results: int) -> list[SearchResult]: ...


_TIMEOUT_S = 10.0


def _http_failure_message(e: httpx.HTTPStatusError) -> str:
    code = e.response.status_code
    if code in (401, 403):
        return f"auth rejected (HTTP {code})"
    if code == 429:
        return f"rate limited (HTTP {code})"
    return f"HTTP {code}"


class TavilyProvider:
    name = "tavily"
    _ENDPOINT = "https://api.tavily.com/search"

    def is_configured(self) -> bool:
        return bool(os.getenv("TAVILY_API_KEY"))

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        api_key = os.getenv("TAVILY_API_KEY", "")
        try:
            with httpx.Client(timeout=_TIMEOUT_S) as client:
                resp = client.post(
                    self._ENDPOINT,
                    json={
                        "api_key": api_key,
                        "query": query,
                        "max_results": max_results,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException:
            raise ProviderUnavailable("timed out") from None
        except httpx.HTTPStatusError as e:
            raise ProviderUnavailable(_http_failure_message(e)) from None
        except httpx.HTTPError as e:
            raise ProviderUnavailable(f"network error: {type(e).__name__}") from None

        return [
            SearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                snippet=item.get("content", ""),
            )
            for item in (data.get("results") or [])
        ]


class BraveProvider:
    name = "brave"
    _ENDPOINT = "https://api.search.brave.com/res/v1/web/search"

    def is_configured(self) -> bool:
        return bool(os.getenv("BRAVE_SEARCH_API_KEY"))

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        api_key = os.getenv("BRAVE_SEARCH_API_KEY", "")
        try:
            with httpx.Client(timeout=_TIMEOUT_S) as client:
                resp = client.get(
                    self._ENDPOINT,
                    params={"q": query, "count": max_results},
                    headers={
                        "X-Subscription-Token": api_key,
                        "Accept": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException:
            raise ProviderUnavailable("timed out") from None
        except httpx.HTTPStatusError as e:
            raise ProviderUnavailable(_http_failure_message(e)) from None
        except httpx.HTTPError as e:
            raise ProviderUnavailable(f"network error: {type(e).__name__}") from None

        web_results = ((data.get("web") or {}).get("results")) or []
        return [
            SearchResult(
                title=item.get("title", ""),
                url=item.get("url", ""),
                snippet=item.get("description", ""),
            )
            for item in web_results
        ]


class DuckDuckGoProvider:
    name = "duckduckgo"

    def is_configured(self) -> bool:
        return True

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        try:
            from ddgs import DDGS
        except ImportError as e:
            raise ProviderUnavailable(f"ddgs not installed: {e}") from None

        try:
            with DDGS() as ddgs:
                raw = list(ddgs.text(query, max_results=max_results))
        except Exception as e:
            raise ProviderUnavailable(f"{type(e).__name__}: {e}") from None

        return [
            SearchResult(
                title=item.get("title", ""),
                url=item.get("href") or item.get("url", ""),
                snippet=item.get("body") or item.get("snippet", ""),
            )
            for item in raw
        ]
