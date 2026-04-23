from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .weather import get_weather

mcp = FastMCP("weather")


@mcp.tool()
def get_weather_tool(city: str) -> str:
    """Get current weather for a city (temperature in °C, wind, conditions). Network call — may be slow or fail."""
    return get_weather(city)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get current weather for a city (temperature in °C, wind speed in km/h, conditions). Uses Open-Meteo; network call may be slow or fail.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name, e.g. 'Berlin', 'New York', 'Tokyo'.",
                }
            },
            "required": ["city"],
        },
    },
}


def dispatch(args: dict) -> str:
    return get_weather(args.get("city", ""))
