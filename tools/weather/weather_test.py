import json

import httpx

from .weather import get_weather


def _mock_httpx_client(monkeypatch, handler):
    """Route all httpx.Client requests through a MockTransport that calls `handler`."""
    transport = httpx.MockTransport(handler)
    original = httpx.Client

    class _PatchedClient(original):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", _PatchedClient)


def test_empty_city_returns_error():
    result = json.loads(get_weather(""))
    assert "error" in result


def test_whitespace_city_returns_error():
    result = json.loads(get_weather("   "))
    assert "error" in result


def test_city_not_found(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"results": []})

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("Nowhereville"))
    assert "error" in result
    assert "not found" in result["error"].lower()


def test_successful_fetch(monkeypatch):
    def handler(request):
        if "geocoding" in str(request.url):
            return httpx.Response(200, json={
                "results": [{"latitude": 52.5, "longitude": 13.4, "name": "Berlin", "country": "Germany"}],
            })
        return httpx.Response(200, json={
            "current_weather": {"temperature": 12.3, "windspeed": 8.5, "weathercode": 2},
        })

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("Berlin"))
    assert result == {
        "city": "Berlin",
        "country": "Germany",
        "temperature_c": 12.3,
        "windspeed_kmh": 8.5,
        "conditions": "partly cloudy",
    }


def test_timeout(monkeypatch):
    def handler(request):
        raise httpx.TimeoutException("timed out")

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("Berlin"))
    assert "error" in result
    assert "timed out" in result["error"].lower()


def test_http_error_status(monkeypatch):
    def handler(request):
        return httpx.Response(503)

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("Berlin"))
    assert "error" in result
    assert "503" in result["error"]


def test_network_error(monkeypatch):
    def handler(request):
        raise httpx.ConnectError("refused")

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("Berlin"))
    assert "error" in result
    assert "ConnectError" in result["error"]


def test_unknown_weather_code(monkeypatch):
    def handler(request):
        if "geocoding" in str(request.url):
            return httpx.Response(200, json={
                "results": [{"latitude": 0, "longitude": 0, "name": "X", "country": "Y"}],
            })
        return httpx.Response(200, json={
            "current_weather": {"temperature": 0, "windspeed": 0, "weathercode": 999},
        })

    _mock_httpx_client(monkeypatch, handler)
    result = json.loads(get_weather("X"))
    assert result["conditions"] == "unknown"
