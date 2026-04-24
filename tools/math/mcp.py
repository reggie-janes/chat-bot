from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .math_funcs import math_func

mcp = FastMCP("math")


@mcp.tool()
def math_tool(function: str, x: float) -> str:
    """Apply a math function (sqrt, exp, ln) to a number."""
    return math_func(function, x)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "math",
        "description": "Apply a math function to a number. Supports sqrt (square root), exp (e^x), and ln (natural logarithm).",
        "parameters": {
            "type": "object",
            "properties": {
                "function": {
                    "type": "string",
                    "enum": ["sqrt", "exp", "ln"],
                    "description": "The function to apply: sqrt (square root, requires x >= 0), exp (e^x, may overflow for large x), ln (natural log, requires x > 0).",
                },
                "x": {
                    "type": "number",
                    "description": "The input value.",
                },
            },
            "required": ["function", "x"],
        },
    },
}


def dispatch(args: dict) -> str:
    return math_func(args["function"], args["x"])
