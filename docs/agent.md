# Agent Package

The `agent/` package is the glue between the user, OpenRouter, and the tools.

## Modules

| File | Purpose |
|------|---------|
| `client.py` | Load `.env` and the `models/` files; build the OpenAI client; expose `CHAT_MODELS`, `SUMMARIZE_MODELS`, and `SYSTEM_PROMPT`. |
| `system_prompt.md` | The system prompt text, loaded at import time by `client.py`. |
| `utils.py` | `format_api_error()`, `_should_fallback()`, `_consume_stream()` — shared helpers for error formatting, retry classification, and stream consumption. |
| `run.py` | `run_agent()` — execute one user turn: stream, dispatch tool calls, loop until the model returns plain text. |
| `loop.py` | `main()` — the REPL: read input, call the agent, handle errors, append turns to the session log, repeat. |
| `session_log.py` | `SessionLog` (append-only Markdown writer; lazy — no file until the first write) and `parse_session_file()` (rebuilds an OpenAI-format message list, tolerates a truncated trailing section). Used by `loop.py` and the `/clear` / `/resume` commands. |
| `test/` | Pytest tests for the above. |

## `client.py`

- `SYSTEM_PROMPT` is read once from `agent/system_prompt.md` at module import.
- `CHAT_MODELS` and `SUMMARIZE_MODELS` are loaded from `models/chat.txt` and `models/summarize.txt` via `load_models(path)`. The loader strips `#` comments and blank lines. If a file is missing or empty, it raises `SystemExit` with a clear message.
- `create_client()` loads `.env`, reads `OPENROUTER_API_KEY`, and builds an `OpenAI` client pointed at `https://openrouter.ai/api/v1`. Missing key → `SystemExit`.

## `run.py`

### `run_agent(client, messages) -> str`

The top-level entry point. Loops:

1. Call `_stream_with_fallback(client, messages)` to get `(content_parts, tool_calls)` from the current model.
2. If there are no tool calls, return the accumulated text.
3. Otherwise, append the assistant message (with its `tool_calls` array) to `messages`, execute each tool call via `execute_tool_call`, append each result as a `role: "tool"` message, and loop.

### `_stream_with_fallback(client, messages)`

Tries each model in `CHAT_MODELS` in order. On a retryable `APIStatusError` (`RateLimitError`, or status in `{402, 408, 429, 500, 502, 503, 504}`):

- If it happened **before** streaming began, swap to the next model silently.
- If it happened **mid-stream**, print `\n[!] <model>: <reason> — switching to <next>` before retrying, so the user understands why the on-screen text stopped. See [model-fallback.md](model-fallback.md).

The assistant message is only appended to history **after** a successful stream, so the same `messages` list is safe to re-send.

### `_consume_stream(stream)`

Walks an OpenRouter streaming response. Two things accumulate:

- **Text deltas** — printed immediately (with an `Agent: ` prefix the first time) so the user sees tokens as they arrive; also collected into `content_parts` for history.
- **Tool-call deltas** — tool calls arrive as fragments: the `id`, the `function.name`, and pieces of `function.arguments` (a streamed JSON string). They are keyed by `tc_delta.index` so multiple parallel tool calls are reassembled correctly.

### `execute_tool_call(tc)`

Takes a reassembled `{"id", "name", "arguments"}` dict, parses the arguments JSON (falling back to `{}` on parse error), looks up the function in `tools.TOOL_FUNCTIONS`, and calls it. Any exception raised by the tool is caught and turned into `{"error": "Tool '<name>' raised <ExceptionType>: <message>"}` so one broken tool can't crash the REPL.

Prints a truncated trace line (`-> calling <name>(...) = ...`) so the user can see what the model chose to do.

## `loop.py`

Plain `while True` REPL:

- Reads input; `quit` / `exit` / Ctrl-C / EOF break out cleanly.
- Slash-command lines (`/context`, `/clear`, `/resume <filename>`) are intercepted before being sent to the model; see `commands/` and the [README](../README.md#slash-commands).
- Records `turn_start` before calling `run_agent`, so on an `OpenAIError` it can `del messages[turn_start:]` to remove the user message *and* any partial assistant/tool messages that `run_agent` may have appended. Ctrl-C mid-turn does the same thing, so interrupting a long tool loop doesn't leave a mangled history.
- On success, appends `{"role": "assistant", "content": reply}` and writes the new tail (`messages[turn_start:]`) to the session log via `ctx.session_log.append_*`. On error rollback nothing is logged — the failed turn never happened.

## `session_log.py`

Append-only Markdown logger. One `SessionLog` per active conversation; `loop.main()` mints one at startup and the `/clear` and `/resume` commands swap it.

- **Lazy creation.** The file is not touched on disk until the first `append_*` call, so a session that immediately runs `/resume` (or just `quit`s) leaves no header-only stub behind.
- **Filename.** `<iso-timestamp>_<8char-random>.md` — random suffix removes collisions between concurrent REPLs, no locking needed.
- **Format.** Each event is a `##` section: `## [<ts>] <role> [<extras>]`. Tool-call args and tool results are wrapped in 4-backtick fences so 3-backtick content (markdown from `web_fetch`, etc.) round-trips cleanly. See [`future/session_persistence.md`](../future/session_persistence.md) for the full sketch.
- **`parse_session_file(path)`** rebuilds an OpenAI-format message list (no system message — caller adds a fresh one). A truncated trailing section (typical of an ungraceful exit) is dropped silently; an earlier malformed section still raises.

## `utils.py`

`format_api_error` special-cases three common OpenRouter failures:

- **`RateLimitError`** — tries to pull the provider's raw message out of `err.body["error"]["metadata"]["raw"]` (OpenRouter-specific); falls back to a generic message.
- **`AuthenticationError`** — points the user at `OPENROUTER_API_KEY`.
- **`APIConnectionError`** — says "check your network".
- **anything else** — `API error: <message>`.
