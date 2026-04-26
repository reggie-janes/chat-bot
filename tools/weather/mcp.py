from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .weather import get_weather

mcp = FastMCP("weather")

DESCRIPTION = "Get current weather for a city (temperature in °C, wind speed in km/h, conditions). Uses Open-Meteo; network call may be slow or fail."


@mcp.tool(description=DESCRIPTION)
def get_weather_tool(city: str) -> str:
    return get_weather(city)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": DESCRIPTION,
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
