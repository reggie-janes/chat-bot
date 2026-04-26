"""Shared helpers for the agent: API error formatting, fallback detection, stream consumption."""

import sys

import openai

_FALLBACK_STATUSES = {402, 408, 429, 500, 502, 503, 504}


def format_api_error(err: openai.OpenAIError) -> str:
    """Turn an OpenAI/OpenRouter SDK error into a human-readable one-liner."""
    if isinstance(err, openai.RateLimitError):
        body = getattr(err, "body", None)
        if isinstance(body, dict):
            meta = (body.get("error") or {}).get("metadata") or {}
            raw = meta.get("raw")
            provider = meta.get("provider_name")
            if raw:
                return f"Rate limited by {provider or 'provider'}: {raw}"
        return "Rate limited. Please wait a moment before retrying."
    if isinstance(err, openai.AuthenticationError):
        return "Authentication failed. Check OPENROUTER_API_KEY in your .env file."
    if isinstance(err, openai.APIConnectionError):
        return "Could not reach OpenRouter. Check your network connection."
    return f"API error: {getattr(err, 'message', None) or err}"


def _should_fallback(e: openai.APIError) -> bool:
    if isinstance(e, openai.APIStatusError):
        return isinstance(e, openai.RateLimitError) or e.status_code in _FALLBACK_STATUSES
    # APIConnectionError / APITimeoutError (no response) and plain APIError
    # (mid-stream SSE error events from OpenRouter, dropped connections) are
    # transient — try the next model rather than bubbling them to the REPL.
    return True


def _consume_stream(stream) -> tuple[list[str], dict[int, dict]]:
    """Read a streaming response, printing text as it arrives and collecting tool-call fragments."""
    content_parts: list[str] = []
    tool_calls: dict[int, dict] = {}
    printed_prefix = False
    empty_chunks = 0

    for chunk in stream:
        if not chunk.choices:
            # OpenRouter providers occasionally emit chunks with no choices
            # (usage-only frames, keepalives). Routine on its own — only
            # worth flagging if the whole stream is like this (see below).
            empty_chunks += 1
            continue
        delta = chunk.choices[0].delta

        if delta.content:
            if not printed_prefix:
                print("Agent: ", end="", flush=True)
                printed_prefix = True
            print(delta.content, end="", flush=True)
            content_parts.append(delta.content)

        if delta.tool_calls:
            # Tool calls stream as fragments keyed by `index` so parallel calls
            # stay separated. `arguments` arrives as a chunked JSON string that
            # we concatenate here and parse once the stream is complete.
            for tc_delta in delta.tool_calls:
                idx = tc_delta.index if tc_delta.index is not None else 0
                slot = tool_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                if tc_delta.id:
                    # Two parallel calls can land in the same slot if a provider
                    # ships them with index=None or resets index per chunk.
                    # Detect by id divergence — we can't recover the lost call,
                    # but failing loud beats sending a Frankenstein tool_call.
                    if slot["id"] and slot["id"] != tc_delta.id:
                        raise ValueError(
                            f"tool-call slot {idx} received conflicting ids "
                            f"({slot['id']!r} then {tc_delta.id!r}); "
                            "two calls likely collapsed into one slot"
                        )
                    slot["id"] = tc_delta.id
                if tc_delta.function:
                    if tc_delta.function.name:
                        slot["name"] = tc_delta.function.name
                    if tc_delta.function.arguments:
                        slot["arguments"] += tc_delta.function.arguments

    if printed_prefix:
        print()

    # If the stream produced nothing usable but did contain empty-choice
    # chunks, the user just saw the agent "freeze". Surface a diagnostic
    # so it's not silent.
    if not content_parts and not tool_calls and empty_chunks:
        print(
            f"[stream] received {empty_chunks} chunk(s) with no choices and no content",
            file=sys.stderr,
        )

    # OpenAI requires assistant.tool_calls[].id to match the tool message's
    # tool_call_id. Some smaller models occasionally drop the id mid-stream;
    # raise here so the next turn's API call doesn't fail with a confusing
    # "no matching call" error after we've already executed the tool.
    for idx, tc in tool_calls.items():
        if not tc["id"]:
            raise ValueError(
                f"tool call at index {idx} missing id (name={tc['name']!r})"
            )

    return content_parts, tool_calls