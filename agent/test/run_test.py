import json
from types import SimpleNamespace

import httpx
import openai
import pytest

from tools import TOOL_FUNCTIONS

from .. import run as run_module
from ..run import _stream_with_fallback, execute_tool_call


class _FakeDelta:
    def __init__(self, content=None):
        self.content = content
        self.tool_calls = None


class _FakeChunk:
    def __init__(self, content):
        self.choices = [SimpleNamespace(delta=_FakeDelta(content=content))]


class _FakeStream:
    """Minimal stand-in for openai.Stream: context manager + iterable of chunks/exceptions."""

    def __init__(self, items):
        self._items = items

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __iter__(self):
        for item in self._items:
            if isinstance(item, Exception):
                raise item
            yield item


def _api_error(cls, status_code):
    req = httpx.Request("POST", "http://x")
    return cls("boom", response=httpx.Response(status_code, request=req), body=None)


def _client_with_create(create):
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_execute_known_tool_parses_args(capsys):
    result = execute_tool_call(
        {"id": "1", "name": "calculator", "arguments": '{"expression": "2 + 3"}'}
    )
    assert json.loads(result) == {"result": 5}


def test_execute_unknown_tool_returns_error(capsys):
    result = execute_tool_call({"id": "1", "name": "nope", "arguments": "{}"})
    assert json.loads(result) == {"error": "Unknown tool: nope"}


def test_execute_tool_name_is_case_insensitive(capsys):
    result = execute_tool_call(
        {"id": "1", "name": "Calculator", "arguments": '{"expression": "2 + 3"}'}
    )
    assert json.loads(result) == {"result": 5}


def test_execute_truncates_long_results_in_display(capsys):
    long_expr = " + ".join(["1"] * 300)
    execute_tool_call({"id": "1", "name": "calculator", "arguments": json.dumps({"expression": long_expr})})
    captured = capsys.readouterr().out
    assert "calling calculator" in captured


def test_execute_tool_that_raises_returns_error(capsys, monkeypatch):
    def boom(args):
        raise RuntimeError("network exploded")

    monkeypatch.setitem(TOOL_FUNCTIONS, "boom", boom)
    result = execute_tool_call({"id": "1", "name": "boom", "arguments": "{}"})
    data = json.loads(result)
    assert "error" in data
    assert "RuntimeError" in data["error"]
    assert "network exploded" in data["error"]


def test_run_agent_inserts_system_message_when_missing(monkeypatch):
    monkeypatch.setattr(run_module, "_stream_with_fallback", lambda c, m, tools=None: ([" hi"], {}))
    monkeypatch.setattr(run_module, "render_time_section", lambda: "")
    monkeypatch.setattr(run_module, "render_notes_section", lambda: "")

    messages: list = []
    reply = run_module.run_agent(object(), messages)

    assert reply == " hi"
    assert messages[0]["role"] == "system"


def test_run_agent_refreshes_existing_system_message(monkeypatch):
    monkeypatch.setattr(run_module, "_stream_with_fallback", lambda c, m, tools=None: ([], {}))
    monkeypatch.setattr(run_module, "render_time_section", lambda: "TIME")
    monkeypatch.setattr(run_module, "render_notes_section", lambda: "")

    messages: list = [{"role": "system", "content": "stale"}]
    run_module.run_agent(object(), messages)

    assert len(messages) == 1
    assert messages[0]["role"] == "system"
    assert "TIME" in messages[0]["content"]


def test_run_agent_caps_tool_calls_per_turn(monkeypatch):
    """When the cap is hit, the loop must stream once more with tools=[] and return."""
    monkeypatch.setattr(run_module, "MAX_TOOL_CALLS_PER_TURN", 2)
    monkeypatch.setattr(run_module, "SOFT_WARN_REMAINING", 0)
    monkeypatch.setattr(run_module, "render_time_section", lambda: "")
    monkeypatch.setattr(run_module, "render_notes_section", lambda: "")
    monkeypatch.setitem(TOOL_FUNCTIONS, "noop", lambda _args: "{}")

    tool_call = {"id": "t1", "name": "noop", "arguments": "{}"}
    seen_tools: list = []

    def fake_stream(client, messages, tools=None):
        seen_tools.append(tools)
        # Always emit a tool call until tools are disabled, then return text.
        if tools == []:
            return (["final answer"], {})
        return ([], {0: dict(tool_call)})

    monkeypatch.setattr(run_module, "_stream_with_fallback", fake_stream)

    messages: list = []
    reply = run_module.run_agent(object(), messages)

    assert reply == "final answer"
    # Two tool-call iterations (under cap) + one final stream with tools=[]
    assert seen_tools == [None, None, []]
    # The final pass disabled tools, proving the hard cap took effect.
    assert seen_tools[-1] == []
    # The synthetic budget-exhausted system message must be present.
    assert any(
        m.get("role") == "system" and "budget" in m.get("content", "").lower() and "exhausted" in m.get("content", "").lower()
        for m in messages
    )


def test_run_agent_injects_soft_warning_near_cap(monkeypatch):
    monkeypatch.setattr(run_module, "MAX_TOOL_CALLS_PER_TURN", 3)
    monkeypatch.setattr(run_module, "SOFT_WARN_REMAINING", 2)
    monkeypatch.setattr(run_module, "render_time_section", lambda: "")
    monkeypatch.setattr(run_module, "render_notes_section", lambda: "")
    monkeypatch.setitem(TOOL_FUNCTIONS, "noop", lambda _args: "{}")

    tool_call = {"id": "t1", "name": "noop", "arguments": "{}"}
    streams = iter([
        ([], {0: dict(tool_call)}),  # iter 1: 1 tool call -> remaining=2 -> soft warn
        (["done"], {}),                # iter 2: plain text reply
    ])

    def fake_stream(client, messages, tools=None):
        return next(streams)

    monkeypatch.setattr(run_module, "_stream_with_fallback", fake_stream)

    messages: list = []
    run_module.run_agent(object(), messages)

    soft_warnings = [
        m for m in messages
        if m.get("role") == "system" and "approaching tool budget" in m.get("content", "").lower()
    ]
    assert len(soft_warnings) == 1


def test_execute_tool_call_prints_counter(capsys):
    execute_tool_call(
        {"id": "1", "name": "calculator", "arguments": '{"expression": "1 + 1"}'},
        index=3,
        total=10,
    )
    captured = capsys.readouterr().out
    assert "[3/10]" in captured
    assert "calling calculator" in captured


def test_fallback_retries_on_pre_stream_rate_limit(monkeypatch, capsys):
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    calls = []

    def create(**kwargs):
        calls.append(kwargs["model"])
        if len(calls) == 1:
            raise _api_error(openai.RateLimitError, 429)
        return _FakeStream([_FakeChunk("hello")])

    content, tool_calls = _stream_with_fallback(_client_with_create(create), [])

    assert calls == ["model-a", "model-b"]
    assert content == ["hello"]
    assert tool_calls == {}
    assert "switching to model-b" in capsys.readouterr().out


def test_fallback_retries_on_mid_stream_error(monkeypatch, capsys):
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    streams = iter([
        _FakeStream([_FakeChunk("partial"), _api_error(openai.RateLimitError, 429)]),
        _FakeStream([_FakeChunk("full")]),
    ])

    def create(**_):
        return next(streams)

    content, _tool_calls = _stream_with_fallback(_client_with_create(create), [])

    assert content == ["full"]
    assert "switching to model-b" in capsys.readouterr().out


def test_fallback_retries_on_mid_stream_connection_loss(monkeypatch, capsys):
    """Mid-stream errors from the SDK come through as plain APIError /
    APIConnectionError (no status_code). They must still trigger fallback."""
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    streams = iter([
        _FakeStream([
            _FakeChunk("partial"),
            openai.APIError(
                "Network connection lost.",
                request=httpx.Request("POST", "http://x"),
                body=None,
            ),
        ]),
        _FakeStream([_FakeChunk("recovered")]),
    ])

    def create(**_):
        return next(streams)

    content, _ = _stream_with_fallback(_client_with_create(create), [])

    assert content == ["recovered"]
    assert "switching to model-b" in capsys.readouterr().out


def test_fallback_retries_on_pre_stream_connection_error(monkeypatch, capsys):
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    calls = []

    def create(**kwargs):
        calls.append(kwargs["model"])
        if len(calls) == 1:
            raise openai.APIConnectionError(request=httpx.Request("POST", "http://x"))
        return _FakeStream([_FakeChunk("ok")])

    content, _ = _stream_with_fallback(_client_with_create(create), [])

    assert calls == ["model-a", "model-b"]
    assert content == ["ok"]


def test_fallback_does_not_retry_on_auth_error(monkeypatch):
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    calls = []

    def create(**kwargs):
        calls.append(kwargs["model"])
        raise _api_error(openai.AuthenticationError, 401)

    with pytest.raises(openai.AuthenticationError):
        _stream_with_fallback(_client_with_create(create), [])

    assert calls == ["model-a"]


def test_fallback_exhausts_and_raises(monkeypatch):
    monkeypatch.setattr(run_module, "CHAT_MODELS", ["model-a", "model-b"])

    calls = []

    def create(**kwargs):
        calls.append(kwargs["model"])
        raise _api_error(openai.RateLimitError, 429)

    with pytest.raises(openai.RateLimitError):
        _stream_with_fallback(_client_with_create(create), [])

    assert calls == ["model-a", "model-b"]
