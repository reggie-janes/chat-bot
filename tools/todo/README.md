# Todo

MCP server that manages an in-memory todo list.

## Tool

**Name:** `manage_todo` (OpenAI) / `manage_todo_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `action` | string | yes | One of `add`, `list`, `remove`. |
| `item` | string | for `add` / `remove` | The todo item text. Ignored for `list`. |

**Returns:** JSON string whose shape depends on the action.

## Examples

```
manage_todo("add", "buy milk")
-> {"status": "added", "item": "buy milk", "total": 1}

manage_todo("list")
-> {"todos": ["buy milk"]}

manage_todo("remove", "buy milk")
-> {"status": "removed", "item": "buy milk", "total": 0}

manage_todo("remove", "nonexistent")
-> {"error": "Item 'nonexistent' not found"}
```

## State

The list lives in a module-level Python list (`_todos`) inside `todo.py`. It is:

- **Not persisted** — restarting the process wipes the list.
- **Process-local** — every consumer of this MCP server sees the same list inside one process, but separate processes have separate lists.

This is deliberate for the educational scope of the project. Swapping `_todos` for a SQLite table or a file-backed store would be a self-contained change.

## Files

- `todo.py` — `manage_todo(action, item)` and the module-level `_todos` list
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `todo_test.py` — pytest cases
