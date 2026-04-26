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


def _stream_with_fallback(
    client: OpenAI, messages: list[Any]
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
    last_error: openai.APIStatusError | None = None
    for i, model in enumerate(CHAT_MODELS):
        try:
            with client.chat.completions.create(
                model=model,
                messages=api_messages,
                tools=TOOL_SCHEMAS,
                stream=True,
            ) as stream:
                return _consume_stream(stream)
        except openai.APIStatusError as e:
            if not _should_fallback(e):
                raise
            last_error = e
            next_model = CHAT_MODELS[i + 1] if i + 1 < len(CHAT_MODELS) else None
            if next_model:
                print(f"\n[!] {model}: {format_api_error(e)} — switching to {next_model}")
    assert last_error is not None
    raise last_error


def execute_tool_call(tc: dict) -> str:
    """Execute a single tool call dict `{id, name, arguments}` and return the result string.

    Wraps dispatch in a try/except so an unexpected tool exception (e.g. an
    unhandled network error) is surfaced back to the model as structured JSON
    rather than crashing the REPL.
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
    print(f"  -> calling {name}({args}) = {display}")
    return result


def run_agent(client: OpenAI, messages: list[Any]) -> str:
    """Run the agent loop: send messages, execute any tool calls, repeat until the model returns plain text."""
    final_content_parts: list[str] = []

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
        content_parts, tool_calls = _stream_with_fallback(client, messages)
        final_content_parts.extend(content_parts)

        if not tool_calls:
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

        for _, tc in sorted(tool_calls.items()):
            result = execute_tool_call(tc)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                    "_ts": datetime.now().isoformat(timespec="seconds"),
                }
            )
