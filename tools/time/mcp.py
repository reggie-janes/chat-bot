from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .time import get_current_time

mcp = FastMCP("time")

DESCRIPTION = (
    "Get the current local date, time, and UTC offset (e.g. UTC+1:30, UTC-2). "
    "A session timestamp is auto-injected into the system prompt and refreshed "
    "when it is more than an hour stale, so prefer trusting that for the current "
    "date/year. Call this tool when you need a fresher reading than the "
    "injected one (e.g. sub-hour precision, or after a long-running task)."
)


@mcp.tool(description=DESCRIPTION)
def get_current_time_tool() -> str:
    return get_current_time()


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "get_current_time",
        "description": DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}


def dispatch(args: dict) -> str:
    return get_current_time()
