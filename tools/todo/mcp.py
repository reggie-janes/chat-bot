from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .todo import manage_todo

mcp = FastMCP("todo")


@mcp.tool()
def manage_todo_tool(action: str, item: str = "") -> str:
    """Manage a todo list. Supports actions: 'add', 'list', 'remove'."""
    return manage_todo(action, item)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "manage_todo",
        "description": "Manage a todo list. Supports actions: 'add', 'list', 'remove'.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["add", "list", "remove"],
                    "description": "The action to perform.",
                },
                "item": {
                    "type": "string",
                    "description": "The todo item text (required for add/remove, ignored for list).",
                },
            },
            "required": ["action"],
        },
    },
}


def dispatch(args: dict) -> str:
    return manage_todo(args["action"], args.get("item", ""))
