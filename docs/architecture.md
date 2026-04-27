# Architecture

A bird's-eye view of how a single user turn flows through the system.

## Components

```
 main.py
    │
    ▼
 agent/loop.py          Interactive REPL
    │   read input, maintain message history
    ▼
 agent/run.py           One agent turn: stream + execute tool calls, loop
    │                       │
    │                       ├──► OpenRouter (OpenAI-compatible API)
    │                       │       uses models from models/chat.txt
    │                       │
    │                       └──► tools/ (local Python dispatch)
    │                               calculator, math, notes, time, weather
    ▼
 agent/client.py        OpenAI client + CHAT_MODELS + SUMMARIZE_MODELS + SYSTEM_PROMPT
```

The same tool package is also exposed as a standalone MCP server via `tools/server.py`, so the tools can be consumed by external MCP clients (e.g. Claude Desktop) — see [tools.md](tools.md).

## A single turn, step by step

1. `agent.loop.main()` reads a line from stdin. Lines starting with `/` are dispatched as slash commands (`/context`, `/clear`, `/resume`); see the [README](../README.md#slash-commands). Otherwise the line is appended as `{"role": "user", ...}` to the conversation history.
2. It calls `run_agent(client, messages)` from `agent.run`.
3. `run_agent` enters a loop:
   1. `_stream_with_fallback` sends the messages + tool schemas to OpenRouter using `stream=True`. If the first model in `models/chat.txt` returns a retryable error, it walks the list (see [model-fallback.md](model-fallback.md)).
   2. `_consume_stream` prints streamed text tokens as they arrive and accumulates any streamed tool-call fragments into a dict keyed by tool-call index.
   3. If no tool calls were requested, the accumulated text is returned — that's the final assistant reply.
   4. Otherwise, the assistant message (with `tool_calls`) is appended to history, each tool call is dispatched locally via `execute_tool_call`, the result is appended as a `role: "tool"` message, and the loop repeats.
4. Back in `loop.main()`, the final reply is appended as `{"role": "assistant", ...}`, the new tail of messages is written to the session log (`agent/session_log.py`, files in gitignored `sessions/`), and we wait for the next user input. On error rollback nothing is logged.

## Error handling surfaces

- **Pre-stream API errors** (auth, 402, 429, 5xx): caught inside `_stream_with_fallback`; retryable ones trigger the model-fallback walk.
- **Mid-stream API errors** (the stream breaks partway through a response): same fallback path, but `_stream_with_fallback` prints a `[!] switching to <next-model>` line so the user sees why the on-screen text stopped.
- **Tool exceptions** (e.g. a network failure inside the weather tool): caught in `execute_tool_call` and surfaced to the model as `{"error": "..."}` JSON — the REPL never crashes from a tool bug.
- **Top-level OpenAI errors** inside `loop.main()`: the user turn is rolled back (the user message is removed from history) and an error line is printed.
- **Ctrl-C / EOF**: cleanly exits or cancels the current turn without corrupting history.

## Why this shape

- **Stateless chat completions.** OpenRouter's chat endpoint is stateless, so the entire message list is re-sent every turn. Falling back between models is just "send the same list to a different model" — no special session handling needed.
- **Local tool execution.** Even though `tools/` also runs as an MCP server, the agent loop does **not** go through MCP. It calls `dispatch(args)` on each tool subpackage directly, so there's no extra process and no IPC.
- **One tool = two surfaces.** Each tool subpackage exposes both an OpenAI schema + `dispatch` (for the agent) and a FastMCP wrapper (for external MCP clients). The underlying implementation function is shared — see [tools.md](tools.md).
