"""Single agent invocation: stream one turn, execute any tool calls, loop until the model returns plain text."""

import json
from datetime import datetime
from typing import Any

import openai
from openai import OpenAI

from tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from tools.notes import render_prompt_section as render_notes_section
from tools.time import render_prompt_section as render_time_section

from .client import CHAT_MODELS, SYSTEM_PROMPT
from .utils import _consume_stream, _should_fallback, format_api_error

MAX_TOOL_CALLS_PER_TURN = 10
SOFT_WARN_REMAINING = 2


def _stream_with_fallback(
    client: OpenAI,
    messages: list[Any],
    tools: list | None = None,
) -> tuple[list[str], dict[int, dict]]:
    """Try each model in CHAT_MODELS in order; return the first success.

    Pre-stream errors (raised by create()) swap silently to the next model.
    Mid-stream errors (raised while iterating chunks) also fall back, but
    announce the switch on a fresh line so the user sees why the partial
    content on screen stopped. The assistant message is only appended to
    history after a successful stream, so retrying with the same `messages`
    is safe.
    """
    # Strip locally-attached metadata (e.g. `_ts`) before sending — the API
    # may reject unknown fields. Local-only keys are conventionally underscored.
    api_messages = [{k: v for k, v in m.items() if not k.startswith("_")} for m in messages]
    tools_arg = TOOL_SCHEMAS if tools is None else tools
    create_kwargs: dict[str, Any] = {"messages": api_messages, "stream": True}
    if tools_arg:
        create_kwargs["tools"] = tools_arg
    last_error: openai.APIError | None = None
    for i, model in enumerate(CHAT_MODELS):
        try:
            with client.chat.completions.create(
                model=model,
                **create_kwargs,
            ) as stream:
                return _consume_stream(stream)
        except openai.APIError as e:
            if not _should_fallback(e):
                raise
            last_error = e
            next_model = CHAT_MODELS[i + 1] if i + 1 < len(CHAT_MODELS) else None
            if next_model:
                print(f"\n[!] {model}: {format_api_error(e)} — switching to {next_model}")
    assert last_error is not None
    raise last_error


def execute_tool_call(tc: dict, index: int | None = None, total: int | None = None) -> str:
    """Execute a single tool call dict `{id, name, arguments}` and return the result string.

    Wraps dispatch in a try/except so an unexpected tool exception (e.g. an
    unhandled network error) is surfaced back to the model as structured JSON
    rather than crashing the REPL. When `index` and `total` are supplied, the
    debug print is prefixed with `[index/total]` so per-turn budget consumption
    is visible.
    """
    name = tc["name"]
    # Small free-tier models occasionally emit malformed JSON. Fall back to {}
    # so the tool at least runs with defaults and returns a structured error
    # rather than crashing the loop.
    try:
        args = json.loads(tc["arguments"]) if tc["arguments"] else {}
    except json.JSONDecodeError:
        args = {}

    # Smaller free-tier models occasionally capitalise the tool name
    # (`Calculator`, `WEATHER`). Fall back to a case-insensitive lookup so
    # the call still dispatches instead of returning "Unknown tool".
    func = TOOL_FUNCTIONS.get(name) or TOOL_FUNCTIONS.get(name.lower())
    if func is None:
        result = json.dumps({"error": f"Unknown tool: {name}"})
    else:
        try:
            result = func(args)
        except Exception as e:
            result = json.dumps({"error": f"Tool {name!r} raised {type(e).__name__}: {e}"})

    display = result if len(result) <= 200 else result[:200] + "..."
    prefix = f"[{index}/{total}] " if index is not None and total is not None else ""
    print(f"  -> {prefix}calling {name}({args}) = {display}")
    return result


def run_agent(client: OpenAI, messages: list[Any]) -> str:
    """Run the agent loop: send messages, execute any tool calls, repeat until the model returns plain text.

    Enforces a hard cap of `MAX_TOOL_CALLS_PER_TURN` tool calls per user turn.
    When the cap is hit, the loop streams one final reply with tools disabled
    so the model is forced to answer with what it already has — preventing
    runaway search/fetch chains from exhausting the context window.
    """
    final_content_parts: list[str] = []
    tool_calls_used = 0
    budget_exhausted = False
    soft_warned = False

    while True:
        # Refresh notes section every iteration (not just per user turn) so a note
        # added by a tool call is visible to the model on the very next stream.
        # Time is seeded/bumped once per user turn in loop.py — here we just render.
        sections = [s for s in (render_time_section(), render_notes_section()) if s]
        extras = "\n\n".join(sections)
        sys_msg = {
            "role": "system",
            "content": SYSTEM_PROMPT + (f"\n\n{extras}" if extras else ""),
        }
        # Tolerate callers that pass an empty list or forget the seed system
        # message — refresh in place when present, prepend otherwise — so a
        # caller bug surfaces as a sensible reply rather than IndexError.
        if messages and messages[0].get("role") == "system":
            messages[0] = sys_msg
        else:
            messages.insert(0, sys_msg)
        # On the budget-exhausted final pass, disable tools so the model can
        # only reply with plain text — a true hard cap, not a polite request.
        tools_arg = [] if budget_exhausted else None
        content_parts, tool_calls = _stream_with_fallback(client, messages, tools=tools_arg)
        final_content_parts.extend(content_parts)

        if not tool_calls or budget_exhausted:
            return "".join(final_content_parts)

        messages.append(
            {
                "role": "assistant",
                "content": "".join(content_parts) or None,
                "tool_calls": [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {"name": tc["name"], "arguments": tc["arguments"]},
                    }
                    for _, tc in sorted(tool_calls.items())
                ],
                "_ts": datetime.now().isoformat(timespec="seconds"),
            }
        )

        for i, (_, tc) in enumerate(sorted(tool_calls.items())):
            current = tool_calls_used + i + 1
            result = execute_tool_call(tc, index=current, total=MAX_TOOL_CALLS_PER_TURN)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                    "_ts": datetime.now().isoformat(timespec="seconds"),
                }
            )
        tool_calls_used += len(tool_calls)

        remaining = MAX_TOOL_CALLS_PER_TURN - tool_calls_used
        if remaining <= 0:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        f"Tool budget of {MAX_TOOL_CALLS_PER_TURN} calls per turn exhausted. "
                        "Reply with a plain-text answer using only what you already have — "
                        "no further tool calls will be executed."
                    ),
                    "_ts": datetime.now().isoformat(timespec="seconds"),
                }
            )
            budget_exhausted = True
        elif remaining <= SOFT_WARN_REMAINING and not soft_warned:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        f"Approaching tool budget ({tool_calls_used}/{MAX_TOOL_CALLS_PER_TURN}). "
                        "Wrap up soon — only plain-text replies will be possible after the cap."
                    ),
                    "_ts": datetime.now().isoformat(timespec="seconds"),
                }
            )
            soft_warned = True
