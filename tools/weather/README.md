# Weather

MCP server that returns the current weather for a city via [Open-Meteo](https://open-meteo.com/). No API key required.

## Tool

**Name:** `get_weather` (OpenAI) / `get_weather_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `city` | string | yes | City name, e.g. `Berlin`, `New York`, `Tokyo`. |

**Returns:** JSON string with `city`, `country`, `temperature_c`, `windspeed_kmh`, and `conditions`, or `{"error": "..."}` on failure.

## Examples

```
get_weather("Berlin")
-> {"city": "Berlin", "country": "Germany",
    "temperature_c": 14.2, "windspeed_kmh": 9.1,
    "conditions": "partly cloudy"}

get_weather("Atlantis")
-> {"error": "City not found: Atlantis"}
```

## How it works

Two HTTP calls go out per invocation:

1. **Geocoding** — `GET https://geocoding-api.open-meteo.com/v1/search?name=<city>&count=1` turns the city name into a latitude/longitude.
2. **Forecast** — `GET https://api.open-meteo.com/v1/forecast?latitude=...&longitude=...&current_weather=true` fetches the current weather for that point.

The numeric `weathercode` returned by Open-Meteo is mapped to a human-readable string through a small [WMO weather-code](https://open-meteo.com/en/docs) table inside `weather.py`. Codes not in the table become `"unknown"`.

## Failure modes

This is the only tool that makes a real network call, so it can fail in ways the other tools cannot. All failures are returned as `{"error": "..."}` JSON — the tool never raises:

| Error | Cause |
|-------|-------|
| `"City name is required"` | Empty or whitespace-only `city`. |
| `"City not found: <name>"` | Geocoder returned no results. |
| `"Weather API timed out"` | Either HTTP call took longer than 10 seconds. |
| `"Weather API returned HTTP <code>"` | Non-2xx response from Open-Meteo. |
| `"Network error: <ExceptionName>"` | DNS failure, TLS error, connection reset, etc. |

The timeout is set in `weather.py` via `_TIMEOUT_S = 10.0`.

## Files

- `weather.py` — `get_weather(city)` plus the WMO code table and HTTP constants
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `weather_test.py` — pytest cases (mocks `httpx` — no real network calls)

## Dependencies

- [`httpx`](https://www.python-httpx.org/) for the HTTP client
