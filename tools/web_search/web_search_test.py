import json

import httpx
import pytest

from . import providers as providers_mod
from . import web_search as ws
from .web_search import search


def _mock_httpx_client(monkeypatch, handler):
    """Route all httpx.Client requests through a MockTransport that calls `handler`."""
    transport = httpx.MockTransport(handler)
    original = httpx.Client

    class _PatchedClient(original):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", _PatchedClient)


@pytest.fixture(autouse=True)
def _isolate_providers(monkeypatch):
    """Each test starts with no API keys and the active-provider list refreshed
    against the current env. After the test, the list is rebuilt so module
    state doesn't leak across tests."""
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    ws._PROVIDERS = ws._select_configured()
    yield
    ws._PROVIDERS = ws._select_configured()


@pytest.fixture
def configure(monkeypatch):
    """Set provider env vars and rebuild the active-provider list."""
    def _configure(**env):
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        ws._PROVIDERS = ws._select_configured()
    return _configure


@pytest.fixture
def block_ddg(monkeypatch):
    """Replace DuckDuckGoProvider.search with one that raises ProviderUnavailable.

    Useful when a test wants only Tavily/Brave to be considered.
    """
    def raise_unavailable(self, query, max_results):
        raise providers_mod.ProviderUnavailable("blocked in tests")

    monkeypatch.setattr(
        providers_mod.DuckDuckGoProvider, "search", raise_unavailable
    )


def test_empty_query_returns_error():
    result = json.loads(search(""))
    assert "error" in result


def test_whitespace_query_returns_error():
    result = json.loads(search("   "))
    assert "error" in result


def test_tavily_success(monkeypatch, configure):
    configure(TAVILY_API_KEY="tk-test")

    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, json={
            "results": [
                {"title": "T1", "url": "https://a.example/", "content": "snip-1"},
                {"title": "T2", "url": "https://b.example/", "content": "snip-2"},
            ],
        })

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(search("python", max_results=2))
    assert result["provider"] == "tavily"
    assert len(result["results"]) == 2
    assert result["results"][0] == {
        "title": "T1", "url": "https://a.example/", "snippet": "snip-1",
    }
    assert all("tavily.com" in u for u in calls)


def test_tavily_429_falls_through_to_brave(monkeypatch, configure):
    configure(TAVILY_API_KEY="tk-test", BRAVE_SEARCH_API_KEY="bk-test")

    seen_hosts = []

    def handler(request):
        seen_hosts.append(request.url.host)
        if "tavily.com" in request.url.host:
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(200, json={
            "web": {"results": [
                {"title": "B1", "url": "https://x.example/", "description": "from brave"},
            ]},
        })

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(search("python"))
    assert result["provider"] == "brave"
    assert result["results"][0]["snippet"] == "from brave"
    assert any("tavily.com" in h for h in seen_hosts)
    assert any("brave.com" in h for h in seen_hosts)


def test_unconfigured_provider_filtered_silently(monkeypatch, configure, capsys):
    """Tavily lacks a key -> dropped from the active list at startup, never
    tried, no stderr noise. Brave answers."""
    configure(BRAVE_SEARCH_API_KEY="bk-test")

    seen_hosts = []

    def handler(request):
        seen_hosts.append(request.url.host)
        return httpx.Response(200, json={
            "web": {"results": [
                {"title": "B", "url": "https://x.example/", "description": "x"},
            ]},
        })

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(search("hi"))
    assert result["provider"] == "brave"
    assert not any("tavily.com" in h for h in seen_hosts)

    err = capsys.readouterr().err
    assert "tavily" not in err
    assert "brave returned" in err


def test_all_providers_fail(monkeypatch, configure):
    configure(TAVILY_API_KEY="tk-test", BRAVE_SEARCH_API_KEY="bk-test")

    def handler(request):
        if "tavily.com" in request.url.host:
            return httpx.Response(401)
        return httpx.Response(503)

    _mock_httpx_client(monkeypatch, handler)

    def ddg_raise(self, query, max_results):
        raise providers_mod.ProviderUnavailable("ddg down")

    monkeypatch.setattr(providers_mod.DuckDuckGoProvider, "search", ddg_raise)

    result = json.loads(search("python"))
    assert "error" in result
    assert result["error"] == "All search providers failed"
    assert any("tavily" in d for d in result["details"])
    assert any("brave" in d for d in result["details"])
    assert any("duckduckgo" in d for d in result["details"])


def test_empty_results_do_not_fall_through(monkeypatch, configure):
    """An empty result list is a legitimate "no matches" answer, not a failure."""
    configure(TAVILY_API_KEY="tk-test", BRAVE_SEARCH_API_KEY="bk-test")

    brave_called = False

    def handler(request):
        nonlocal brave_called
        if "tavily.com" in request.url.host:
            return httpx.Response(200, json={"results": []})
        brave_called = True
        return httpx.Response(200, json={"web": {"results": []}})

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(search("nothing matches"))
    assert result["provider"] == "tavily"
    assert result["results"] == []
    assert brave_called is False


def test_max_results_forwarded_to_tavily(monkeypatch, configure):
    configure(TAVILY_API_KEY="tk-test")
    captured = {}

    def handler(request):
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"results": []})

    _mock_httpx_client(monkeypatch, handler)
    json.loads(search("q", max_results=8))
    assert captured["body"]["max_results"] == 8


def test_duckduckgo_used_when_no_keys(monkeypatch):
    class _FakeDDGS:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def text(self, query, max_results):
            return [
                {"title": "D1", "href": "https://d.example/", "body": "duck snippet"},
            ]

    fake_module = type("M", (), {"DDGS": _FakeDDGS})
    monkeypatch.setitem(__import__("sys").modules, "ddgs", fake_module)

    result = json.loads(search("python"))
    assert result["provider"] == "duckduckgo"
    assert result["results"][0] == {
        "title": "D1", "url": "https://d.example/", "snippet": "duck snippet",
    }
