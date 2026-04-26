from types import SimpleNamespace

import httpx
import openai
import pytest

from ..utils import _consume_stream, format_api_error


def _fake_response() -> httpx.Response:
    return httpx.Response(status_code=429, request=httpx.Request("POST", "https://x"))


def test_rate_limit_without_body():
    err = openai.RateLimitError("rate limited", response=_fake_response(), body=None)
    assert format_api_error(err) == "Rate limited. Please wait a moment before retrying."


def test_rate_limit_extracts_provider_raw_message():
    body = {"error": {"metadata": {"raw": "quota exceeded", "provider_name": "acme"}}}
    err = openai.RateLimitError("rate limited", response=_fake_response(), body=body)
    assert format_api_error(err) == "Rate limited by acme: quota exceeded"


def test_rate_limit_raw_without_provider():
    body = {"error": {"metadata": {"raw": "slow down"}}}
    err = openai.RateLimitError("rate limited", response=_fake_response(), body=body)
    assert format_api_error(err) == "Rate limited by provider: slow down"


def test_authentication_error():
    err = openai.AuthenticationError(
        "bad key",
        response=httpx.Response(status_code=401, request=httpx.Request("POST", "https://x")),
        body=None,
    )
    assert "OPENROUTER_API_KEY" in format_api_error(err)


def test_connection_error():
    err = openai.APIConnectionError(request=httpx.Request("POST", "https://x"))
    assert "Could not reach OpenRouter" in format_api_error(err)


def test_generic_error_falls_back_to_message():
    class Dummy(openai.OpenAIError):
        message = "boom"

    assert format_api_error(Dummy()) == "API error: boom"


def _tool_chunk(index, *, id=None, name=None, arguments=None):
    fn = SimpleNamespace(name=name, arguments=arguments) if (name or arguments) else None
    tc = SimpleNamespace(index=index, id=id, function=fn)
    delta = SimpleNamespace(content=None, tool_calls=[tc])
    return SimpleNamespace(choices=[SimpleNamespace(delta=delta)])


def test_consume_stream_raises_when_tool_call_id_missing(capsys):
    # Stream emits the function name + arguments but never an id — some
    # smaller models do this under load.
    stream = [_tool_chunk(0, name="calculator", arguments='{"expression": "1"}')]
    with pytest.raises(ValueError, match="missing id"):
        _consume_stream(stream)


def test_consume_stream_raises_on_conflicting_ids_in_same_slot(capsys):
    # Provider buggily ships two parallel calls with the same index — second
    # call's id arrives where the first call's id already lives.
    stream = [
        _tool_chunk(0, id="call_a", name="calculator"),
        _tool_chunk(0, id="call_b", name="calculator"),
    ]
    with pytest.raises(ValueError, match="conflicting ids"):
        _consume_stream(stream)


def test_consume_stream_accepts_tool_call_with_id(capsys):
    stream = [
        _tool_chunk(0, id="call_1", name="calculator"),
        _tool_chunk(0, arguments='{"expression": "1"}'),
    ]
    content, tool_calls = _consume_stream(stream)
    assert content == []
    assert tool_calls == {0: {"id": "call_1", "name": "calculator", "arguments": '{"expression": "1"}'}}


def test_consume_stream_warns_when_only_empty_chunks(capsys):
    # Provider emits nothing but choices=[] frames — the user-visible symptom
    # is the agent freezing with no content. We should leave a diagnostic.
    empty = SimpleNamespace(choices=[])
    content, tool_calls = _consume_stream([empty, empty, empty])
    assert content == []
    assert tool_calls == {}
    err = capsys.readouterr().err
    assert "3 chunk(s) with no choices" in err


def test_consume_stream_silent_when_empty_chunks_mixed_with_content(capsys):
    empty = SimpleNamespace(choices=[])
    content_chunk = SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content="hi", tool_calls=None))]
    )
    content, _ = _consume_stream([empty, content_chunk, empty])
    assert content == ["hi"]
    assert capsys.readouterr().err == ""
