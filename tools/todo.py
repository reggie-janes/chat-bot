import json

# In-memory todo list
_todos: list[str] = []


def manage_todo(action: str, item: str = "") -> str:
    """Add, list, or remove items from the todo list."""
    match action:
        case "add":
            if not item:
                return json.dumps({"error": "Item text is required for 'add'"})
            _todos.append(item)
            return json.dumps({"status": "added", "item": item, "total": len(_todos)})
        case "list":
            return json.dumps({"todos": _todos})
        case "remove":
            if item in _todos:
                _todos.remove(item)
                return json.dumps({"status": "removed", "item": item, "total": len(_todos)})
            return json.dumps({"error": f"Item '{item}' not found"})
        case _:
            return json.dumps({"error": f"Unknown action '{action}'. Use add, list, or remove."})
