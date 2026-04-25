from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .notes import manage_notes

mcp = FastMCP("notes")


@mcp.tool()
def manage_notes_tool(
    action: str,
    body: str = "",
    slug: str = "",
    note_id: str = "",
    expires_in: str = "",
    expires_at: str = "",
) -> str:
    """Persistent freeform notes. Actions: 'add', 'list', 'remove'.

    Notes are auto-injected into the assistant's system prompt every turn, so
    anything you store here is visible without an extra `list` call.
    """
    return manage_notes(action, body, slug, note_id, expires_in, expires_at)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "manage_notes",
        "description": (
            "Manage persistent freeform notes that are auto-injected into the "
            "assistant's system prompt every turn (so you don't need to call 'list' "
            "to see them). Actions: 'add', 'list', 'remove'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["add", "list", "remove"],
                    "description": "The action to perform.",
                },
                "body": {
                    "type": "string",
                    "description": "Note text. Required for 'add'.",
                },
                "slug": {
                    "type": "string",
                    "description": (
                        "Optional short human-readable slug for the filename "
                        "(e.g. 'meeting-notes'). Auto-derived from body if omitted."
                    ),
                },
                "note_id": {
                    "type": "string",
                    "description": (
                        "Note id from a prior 'add' or 'list' result. Required for 'remove'."
                    ),
                },
                "expires_in": {
                    "type": "string",
                    "description": (
                        "Optional relative TTL like '30m', '2h', '3d', '1w' "
                        "(suffixes: s/m/h/d/w). Use this OR expires_at, not both."
                    ),
                },
                "expires_at": {
                    "type": "string",
                    "description": (
                        "Optional absolute ISO 8601 datetime, e.g. "
                        "'2026-04-26T18:00:00Z'. Use this OR expires_in, not both."
                    ),
                },
            },
            "required": ["action"],
        },
    },
}


def dispatch(args: dict) -> str:
    return manage_notes(
        action=args["action"],
        body=args.get("body", ""),
        slug=args.get("slug", ""),
        note_id=args.get("note_id", ""),
        expires_in=args.get("expires_in", ""),
        expires_at=args.get("expires_at", ""),
    )
