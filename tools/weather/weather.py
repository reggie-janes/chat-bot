import json

import httpx

_GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_TIMEOUT_S = 10.0

_WMO_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "depositing rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "light rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "light snow",
    73: "moderate snow",
    75: "heavy snow",
    77: "snow grains",
    80: "rain showers",
    81: "heavy rain showers",
    82: "violent rain showers",
    85: "snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
    99: "thunderstorm with heavy hail",
}


def get_weather(city: str) -> str:
    """Fetch current weather for a city via Open-Meteo (no API key required).

    All failures — bad input, unknown city, timeouts, HTTP and network errors —
    are returned as `{"error": "..."}` JSON. This function never raises, so
    the agent loop can forward the result straight back to the model.
    """
    if not city or not city.strip():
        return json.dumps({"error": "City name is required"})

    # Two-step: geocode the name to lat/lon, then fetch the forecast for that
    # point. Reuse a single httpx.Client so the second request benefits from
    # the already-warm connection.
    try:
        with httpx.Client(timeout=_TIMEOUT_S) as client:
            geo = client.get(_GEOCODE_URL, params={"name": city, "count": 1})
            geo.raise_for_status()
            results = (geo.json().get("results") or [])
            if not results:
                return json.dumps({"error": f"City not found: {city}"})

            place = results[0]
            forecast = client.get(
                _FORECAST_URL,
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current_weather": True,
                },
            )
            forecast.raise_for_status()
            cw = forecast.json().get("current_weather") or {}

        return json.dumps({
            "city": place.get("name", city),
            "country": place.get("country", ""),
            "temperature_c": cw.get("temperature"),
            "windspeed_kmh": cw.get("windspeed"),
            "conditions": _WMO_CODES.get(cw.get("weathercode"), "unknown"),
        })
    except httpx.TimeoutException:
        return json.dumps({"error": "Weather API timed out"})
    except httpx.HTTPStatusError as e:
        return json.dumps({"error": f"Weather API returned HTTP {e.response.status_code}"})
    except httpx.HTTPError as e:
        return json.dumps({"error": f"Network error: {type(e).__name__}"})
