"""Single agent invocation: stream one turn, execute any tool calls, loop until the model returns plain text."""

import json
from typing import Any

from openai import OpenAI

from tools import TOOL_FUNCTIONS, TOOL_SCHEMAS

from .client import MODEL


def _consume_stream(stream) -> tuple[list[str], dict[int, dict]]:
    """Read a streaming response, printing text as it arrives and collecting tool-call fragments."""
    content_parts: list[str] = []
    tool_calls: dict[int, dict] = {}
    printed_prefix = False

    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta

        if delta.content:
            if not printed_prefix:
                print("Agent: ", end="", flush=True)
                printed_prefix = True
            print(delta.content, end="", flush=True)
            content_parts.append(delta.content)

        if delta.tool_calls:
            for tc_delta in delta.tool_calls:
                idx = tc_delta.index if tc_delta.index is not None else 0
                slot = tool_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc_delta.id:
                    slot["id"] = tc_delta.id
                if tc_delta.function:
                    if tc_delta.function.name:
                        slot["name"] = tc_delta.function.name
                    if tc_delta.function.arguments:
                        slot["arguments"] += tc_delta.function.arguments

    if printed_prefix:
        print()

    return content_parts, tool_calls


def execute_tool_call(tc: dict) -> str:
    """Execute a single tool call dict `{id, name, arguments}` and return the result string.

    Wraps dispatch in a try/except so an unexpected tool exception (e.g. an
    unhandled network error) is surfaced back to the model as structured JSON
    rather than crashing the REPL.
    """
    name = tc["name"]
    try:
        args = json.loads(tc["arguments"]) if tc["arguments"] else {}
    except json.JSONDecodeError:
        args = {}

    func = TOOL_FUNCTIONS.get(name)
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
        with client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
            stream=True,
        ) as stream:
            content_parts, tool_calls = _consume_stream(stream)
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
            }
        )

        for _, tc in sorted(tool_calls.items()):
            result = execute_tool_call(tc)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                }
            )
