# Architecture

A bird's-eye view of how a single user turn flows through the system.

## The REPL loop, at a glance

```mermaid
flowchart TD
    classDef user fill:#fef3c7,stroke:#b45309,color:#78350f
    classDef agent fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef tool fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef error fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    classDef io fill:#ede9fe,stroke:#7c3aed,color:#4c1d95

    Start([▶ start REPL]):::user
    Input["read input<br/><i>You:</i>"]:::user
    SlashQ{"line starts<br/>with /?"}:::user
    Slash["slash command<br/>/clear · /resume · /context"]:::user

    Refresh["refresh session time<br/>append user message"]:::agent
    Stream["stream completion<br/>OpenRouter + TOOL_SCHEMAS"]:::agent
    FbQ{"retryable<br/>API error?"}:::error
    Next["walk models/chat.txt<br/>announce mid-stream switch"]:::agent
    Roll["rollback turn<br/>print error"]:::error

    ToolQ{"tool calls?"}:::agent
    AppendA["append assistant<br/>(content + tool_calls)"]:::agent
    Dispatch["execute_tool_call · per call<br/>append role:tool result"]:::tool
    BudgetQ{"budget<br/>remaining?"}:::agent
    Final["final pass<br/>tools disabled"]:::agent

    Done["append assistant reply<br/>session_log.append"]:::io

    Start --> Input
    Input --> SlashQ
    SlashQ -->|yes| Slash --> Input
    SlashQ -->|no| Refresh --> Stream
    Stream -.->|fail| FbQ
    FbQ -->|yes| Next --> Stream
    FbQ -->|no| Roll --> Input
    Stream -->|ok| ToolQ
    ToolQ -->|no| Done --> Input
    ToolQ -->|yes| AppendA --> Dispatch --> BudgetQ
    BudgetQ -->|yes| Stream
    BudgetQ -->|no| Final --> Done
```

Yellow nodes are user-facing REPL plumbing, blue nodes are the agent layer
talking to OpenRouter, green is local tool dispatch, red is error
handling, and purple is durable I/O (the session log).

## Components

```
 main.py
    │
    ▼
 agent/loop.py          Interactive REPL
    │   read input, intercept slash commands, maintain message history
    ▼
 agent/run.py           One agent turn: stream + execute tool calls, loop
    │                       │
    │                       ├──► OpenRouter (OpenAI-compatible API)
    │                       │       uses models from models/chat.txt
    │                       │
    │                       └──► tools/ (local Python dispatch)
    │                               calculator, math, notes, time, weather,
    │                               web_search, web_fetch, web_research
    ▼
 agent/client.py        OpenAI client + CHAT_MODELS + SUMMARIZE_MODELS + SYSTEM_PROMPT
```

The same tool package is also exposed as a standalone MCP server via
`tools/server.py`, so the tools can be consumed by external MCP clients
(e.g. Claude Desktop) — see [tools.md](tools.md).

## A single turn, step by step

1. `agent.loop.main()` reads a line from stdin. Lines starting with `/` are dispatched as slash commands (`/context`, `/clear`, `/resume`); see the [README](../README.md#slash-commands). Otherwise the line is appended as `{"role": "user", ...}` to the conversation history, after `refresh_session_time()` seeds/bumps the injected session timestamp once per user turn.
2. It calls `run_agent(client, messages)` from `agent.run`.
3. `run_agent` enters a loop:
   1. The system message is rebuilt every iteration to splice in the live `time` and `notes` prompt sections, so a note written by a tool call is visible on the very next stream.
   2. `_stream_with_fallback` sends the messages + tool schemas to OpenRouter using `stream=True`. If the current model returns a retryable error, it walks `models/chat.txt` (see [model-fallback.md](model-fallback.md)).
   3. `_consume_stream` prints streamed text tokens as they arrive and accumulates any streamed tool-call fragments into a dict keyed by tool-call index.
   4. If no tool calls were requested, the accumulated text is returned — that's the final assistant reply.
   5. Otherwise, the assistant message (with `tool_calls`) is appended to history, each tool call is dispatched locally via `execute_tool_call`, the result is appended as a `role: "tool"` message, and the loop repeats.
   6. A hard cap of `MAX_TOOL_CALLS_PER_TURN` (currently 10) caps runaway tool chains. Two turns from the cap, a soft system warning is appended; once the cap is hit, one final stream is issued with `tools=[]` so the model can only reply with plain text.
4. Back in `loop.main()`, the final reply is appended as `{"role": "assistant", ...}`, the new tail of messages is written to the session log (`agent/session_log.py`, files in gitignored `sessions/`), and we wait for the next user input. On error rollback nothing is logged.

## Error handling surfaces

- **Pre-stream API errors** (auth, 402, 429, 5xx): caught inside `_stream_with_fallback`; retryable ones trigger the model-fallback walk.
- **Mid-stream API errors** (the stream breaks partway through a response): same fallback path, but `_stream_with_fallback` prints a `[!] switching to <next-model>` line so the user sees why the on-screen text stopped.
- **Tool exceptions** (e.g. a network failure inside the weather tool): caught in `execute_tool_call` and surfaced to the model as `{"error": "..."}` JSON — the REPL never crashes from a tool bug.
- **Top-level OpenAI errors** inside `loop.main()`: the user turn is rolled back (the user message *and* any partial assistant/tool messages `run_agent` appended are removed) and an error line is printed.
- **Ctrl-C / EOF**: cleanly exits or cancels the current turn without corrupting history.

## Why this shape

- **Stateless chat completions.** OpenRouter's chat endpoint is stateless, so the entire message list is re-sent every turn. Falling back between models is just "send the same list to a different model" — no special session handling needed.
- **Local tool execution.** Even though `tools/` also runs as an MCP server, the agent loop does **not** go through MCP. It calls `dispatch(args)` on each tool subpackage directly, so there's no extra process and no IPC.
- **One tool = two surfaces.** Each tool subpackage exposes both an OpenAI schema + `dispatch` (for the agent) and a FastMCP wrapper (for external MCP clients). The underlying implementation function is shared — see [tools.md](tools.md).
- **Two model chains, not one.** `models/chat.txt` drives the main agent (must support tool calling). `models/summarize.txt` drives the `web_research` summariser (no tool-calling requirement), so each role can be tuned independently.
