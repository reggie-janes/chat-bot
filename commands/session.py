"""`/session` command: print the current REPL message history with timestamps."""

from typing import Any


def _format_assistant(msg: dict, ts: str) -> list[str]:
    out = []
    tool_calls = msg.get("tool_calls")
    suffix = " (tool calls)" if tool_calls else ""
    out.append(f"[{ts}] assistant{suffix}")
    content = msg.get("content")
    if content:
        out.append(f"  {content}")
    if tool_calls:
        for tc in tool_calls:
            fn = tc.get("function", {})
            out.append(f"  -> {fn.get('name', '?')}({fn.get('arguments', '')})")
    return out


def _format_tool(msg: dict, ts: str, tool_name: str | None) -> list[str]:
    label = f"tool {tool_name}" if tool_name else "tool"
    return [f"[{ts}] {label}", f"  {msg.get('content', '')}"]


def _format_user(msg: dict, ts: str) -> list[str]:
    return [f"[{ts}] user", f"  {msg.get('content', '')}"]


def run(messages: list[Any], args: str) -> None:
    """Print every non-system message in `messages` with role + timestamp."""
    # Map tool_call_id -> tool name by walking assistant messages so we can
    # label tool-result rows with the function that produced them.
    tool_names: dict[str, str] = {}
    for m in messages:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                tool_names[tc["id"]] = tc.get("function", {}).get("name", "?")

    if len(messages) <= 1:
        print("(no messages yet)")
        return

    for msg in messages[1:]:
        ts = msg.get("_ts") or "no timestamp"
        role = msg.get("role")
        if role == "user":
            lines = _format_user(msg, ts)
        elif role == "assistant":
            lines = _format_assistant(msg, ts)
        elif role == "tool":
            lines = _format_tool(msg, ts, tool_names.get(msg.get("tool_call_id", "")))
        else:
            lines = [f"[{ts}] {role}", f"  {msg.get('content', '')}"]
        print("\n".join(lines))
        print()
