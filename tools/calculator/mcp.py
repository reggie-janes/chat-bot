from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .calculator import calculator

mcp = FastMCP("calculator")

DESCRIPTION = "Evaluate a simple math expression (e.g. '2 + 2', '3.14 * 10**2')."


@mcp.tool(description=DESCRIPTION)
def calculator_tool(expression: str) -> str:
    return calculator(expression)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": DESCRIPTION,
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
