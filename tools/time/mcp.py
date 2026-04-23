from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .time import get_current_time

mcp = FastMCP("time")


@mcp.tool()
def get_current_time_tool() -> str:
    """Get the current local date, time, and UTC offset (e.g. UTC+1:30, UTC-2)."""
    return get_current_time()


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "get_current_time",
        "description": "Get the current local date, time, and UTC offset (e.g. UTC+1:30, UTC-2).",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}


def dispatch(args: dict) -> str:
    return get_current_time()
