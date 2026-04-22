from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .calculator import calculator

mcp = FastMCP("calculator")


@mcp.tool()
def calculator_tool(expression: str) -> str:
    """Evaluate a simple math expression (e.g. '2 + 2', '3.14 * 10**2')."""
    return calculator(expression)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Evaluate a simple math expression (e.g. '2 + 2', '3.14 * 10**2').",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "The math expression to evaluate.",
                }
            },
            "required": ["expression"],
        },
    },
}


def dispatch(args: dict) -> str:
    return calculator(args["expression"])
