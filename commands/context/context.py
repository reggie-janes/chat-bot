"""`/context` — print session metrics: turn count, tool calls, message count, char count."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .. import Context


def run(ctx: "Context", args: str) -> None:
    msgs = ctx.messages
    user_turns = sum(1 for m in msgs if m.get("role") == "user")
    tool_calls = sum(
        len(m.get("tool_calls") or [])
        for m in msgs
        if m.get("role") == "assistant"
    )
    non_system = sum(1 for m in msgs if m.get("role") != "system")
    chars = sum(
        len(m["content"])
        for m in msgs
        if isinstance(m.get("content"), str)
    )

    print(f"Session: {ctx.session_log.path.name}")
    print(f"  user turns:    {user_turns}")
    print(f"  tool calls:    {tool_calls}")
    print(f"  messages:      {non_system} (excl system)")
    print(f"  approx chars:  {chars}")
