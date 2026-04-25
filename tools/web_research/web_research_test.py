import json

import openai
import pytest

from . import web_research as wr_mod
from .web_research import _PER_SOURCE_CHARS, _TRUNCATION_MARKER, research


class _FakeMessage:
    def __init__(self, content: str | None):
        self.content = content


class _FakeChoice:
    def __init__(self, content: str | None):
        self.message = _FakeMessage(content)


class _FakeCompletion:
    def __init__(self, content: str | None):
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    """Pops one item per `create()` call. String → completion, exception → raise."""

    def __init__(self, queue):
        self.queue = list(queue)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if not self.queue:
            raise RuntimeError("Fake client out of responses")
        item = self.queue.pop(0)
        if isinstance(item, BaseException):
            raise item
        return _FakeCompletion(item)


class _FakeChat:
    def __init__(self, completions):
        self.completions = completions


class _FakeClient:
    def __init__(self, queue):
        self.completions = _FakeCompletions(queue)
        self.chat = _FakeChat(self.completions)


@pytest.fixture
def patch_summariser(monkeypatch):
    """Returns a function that installs a fake client with the given queue and model list."""

    def _install(queue, models=("m1",)):
        fake = _FakeClient(queue)
        monkeypatch.setattr(wr_mod, "_get_client", lambda: fake)
        monkeypatch.setattr(wr_mod, "_get_models", lambda: list(models))
        return fake

    return _install


@pytest.fixture
def patch_search(monkeypatch):
    def _install(payload):
        monkeypatch.setattr(wr_mod, "search", lambda q, max_results: json.dumps(payload))

    return _install


@pytest.fixture
def patch_fetch(monkeypatch):
    """`mapping` is a dict url -> dict (success: title/url/content) or {"error": ...}."""

    def _install(mapping):
        def fake_fetch(url):
            if url in mapping:
                return json.dumps(mapping[url])
            return json.dumps({"error": "no mock for url"})

        monkeypatch.setattr(wr_mod, "fetch", fake_fetch)

    return _install


def test_empty_query_returns_error():
    result = json.loads(research("", "summarise"))
    assert "error" in result


def test_empty_prompt_returns_error():
    result = json.loads(research("python", ""))
    assert "error" in result


def test_happy_path(patch_search, patch_fetch, patch_summariser):
    patch_search({
        "provider": "tavily",
        "results": [
            {"title": "Doc", "url": "https://a.example/", "snippet": "snip"},
        ],
    })
    patch_fetch({
        "https://a.example/": {
            "url": "https://a.example/",
            "title": "Doc",
            "content": "Page body text.",
        },
    })
    fake = patch_summariser(["ANSWER [1]"], models=["m1"])

    result = json.loads(research("python", "What is it?", n=1))

    assert result["answer"] == "ANSWER [1]"
    assert result["model"] == "m1"
    assert result["sources"] == [{"title": "Doc", "url": "https://a.example/"}]
    assert len(fake.completions.calls) == 1


def test_summariser_fallback(patch_search, patch_fetch, patch_summariser, capsys):
    patch_search({
        "provider": "tavily",
        "results": [{"title": "T", "url": "https://a.example/", "snippet": "s"}],
    })
    patch_fetch({
        "https://a.example/": {
            "url": "https://a.example/",
            "title": "T",
            "content": "body",
        },
    })
    queue = [openai.OpenAIError("rate limited"), "FALLBACK ANSWER"]
    fake = patch_summariser(queue, models=["m1", "m2"])

    result = json.loads(research("q", "p", n=1))

    assert result["answer"] == "FALLBACK ANSWER"
    assert result["model"] == "m2"
    assert len(fake.completions.calls) == 2
    err = capsys.readouterr().err
    assert "m1" in err
    assert "switching to m2" in err


def test_all_summarisers_fail(patch_search, patch_fetch, patch_summariser, capsys):
    patch_search({
        "provider": "tavily",
        "results": [{"title": "T", "url": "https://a.example/", "snippet": "snip-text"}],
    })
    patch_fetch({
        "https://a.example/": {"url": "https://a.example/", "title": "T", "content": "body"},
    })
    queue = [openai.OpenAIError("e1"), openai.OpenAIError("e2")]
    patch_summariser(queue, models=["m1", "m2"])

    result = json.loads(research("q", "p", n=1))

    assert "error" in result
    assert "Summariser failed" in result["error"]
    assert "answer" not in result
    assert result["sources"] == [
        {"title": "T", "url": "https://a.example/", "snippet": "snip-text"}
    ]
    assert "all summariser models failed" in capsys.readouterr().err


def test_search_fails(patch_search, patch_summariser):
    patch_search({"error": "search providers down"})
    fake = patch_summariser(["should not be called"], models=["m1"])

    result = json.loads(research("q", "p", n=1))

    assert result == {"error": "search providers down"}
    assert fake.completions.calls == []


def test_fetch_partial_failure(patch_search, patch_fetch, patch_summariser):
    patch_search({
        "provider": "tavily",
        "results": [
            {"title": "A", "url": "https://a.example/", "snippet": "sa"},
            {"title": "B", "url": "https://b.example/", "snippet": "sb"},
            {"title": "C", "url": "https://c.example/", "snippet": "sc"},
        ],
    })
    patch_fetch({
        "https://a.example/": {"url": "https://a.example/", "title": "A", "content": "body-A"},
        "https://b.example/": {"error": "HTTP 500"},
        "https://c.example/": {"url": "https://c.example/", "title": "C", "content": "body-C"},
    })
    fake = patch_summariser(["A and C"], models=["m1"])

    result = json.loads(research("q", "p", n=3))

    assert result["answer"] == "A and C"
    assert {s["url"] for s in result["sources"]} == {
        "https://a.example/",
        "https://c.example/",
    }
    user_msg = fake.completions.calls[0]["messages"][1]["content"]
    assert "https://a.example/" in user_msg
    assert "https://c.example/" in user_msg
    assert "https://b.example/" not in user_msg


def test_all_fetches_fail(patch_search, patch_fetch, patch_summariser):
    patch_search({
        "provider": "tavily",
        "results": [
            {"title": "A", "url": "https://a.example/", "snippet": "sa"},
            {"title": "B", "url": "https://b.example/", "snippet": "sb"},
        ],
    })
    patch_fetch({
        "https://a.example/": {"error": "timed out"},
        "https://b.example/": {"error": "HTTP 500"},
    })
    fake = patch_summariser(["should not be called"], models=["m1"])

    result = json.loads(research("q", "p", n=2))

    assert result["error"] == "All page fetches failed"
    assert {s["url"] for s in result["sources"]} == {
        "https://a.example/",
        "https://b.example/",
    }
    assert fake.completions.calls == []


def test_per_source_truncation(patch_search, patch_fetch, patch_summariser):
    big = "x" * (_PER_SOURCE_CHARS + 5_000)
    patch_search({
        "provider": "tavily",
        "results": [{"title": "Big", "url": "https://big.example/", "snippet": "s"}],
    })
    patch_fetch({
        "https://big.example/": {
            "url": "https://big.example/",
            "title": "Big",
            "content": big,
        },
    })
    fake = patch_summariser(["ok"], models=["m1"])

    research("q", "p", n=1)

    user_msg = fake.completions.calls[0]["messages"][1]["content"]
    assert _TRUNCATION_MARKER in user_msg
    # The page body inside the user message must not exceed the per-source cap
    # plus the truncation marker length. Headers/Question prefix add a small
    # constant, so check the body run of x's directly.
    longest_x_run = max((len(s) for s in user_msg.split() if set(s) == {"x"}), default=0)
    assert longest_x_run <= _PER_SOURCE_CHARS


def test_empty_summariser_response_falls_through(
    patch_search, patch_fetch, patch_summariser, capsys
):
    patch_search({
        "provider": "tavily",
        "results": [{"title": "T", "url": "https://a.example/", "snippet": "s"}],
    })
    patch_fetch({
        "https://a.example/": {"url": "https://a.example/", "title": "T", "content": "body"},
    })
    fake = patch_summariser(["", "real answer"], models=["m1", "m2"])

    result = json.loads(research("q", "p", n=1))

    assert result["answer"] == "real answer"
    assert result["model"] == "m2"
    assert len(fake.completions.calls) == 2
    err = capsys.readouterr().err
    assert "m1: empty response" in err
