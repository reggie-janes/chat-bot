import httpx
import openai

from ..errors import format_api_error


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
