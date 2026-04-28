# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

An educational AI tool-using agent built with Python. Uses OpenRouter (OpenAI-compatible API) with a free Llama model to demonstrate tool calling in a ReAct-style loop.

## Development Environment

- **Python**: 3.14 (via devcontainer)
- **Package manager**: uv
- **Container**: Dev Container based on `mcr.microsoft.com/devcontainers/python:2-3.14-trixie`

To develop, open this project in a devcontainer-compatible editor (e.g., VS Code with the Dev Containers extension).

## Setup

1. `cp .env.example .env` and add your OpenRouter API key
2. `uv sync` to install dependencies

## Running

```bash
uv run python main.py
```

## Testing

```bash
uv run pytest
```

## MCP Server

```bash
uv run fastmcp run tools/server.py
```

## Architecture

- **main.py** — Root entry point. Imports `main` from `agent.loop` and runs it (launched via `python main.py`).
- **models/** — Ordered fallback chains of OpenRouter model IDs (one per line, `#` comments). Tried in order; fall back on rate-limit / quota / 5xx.
  - `chat.txt` — main agent models (must support tool calling)
  - `summarize.txt` — `web_research` summariser models (tool calling not required)
- **agent/** — Agent package.
  - `client.py` — loads `.env` and the `models/` files, builds the OpenAI client, exposes `CHAT_MODELS`, `SUMMARIZE_MODELS`, and `SYSTEM_PROMPT`
  - `system_prompt.md` — system prompt text
  - `utils.py` — `format_api_error()` for OpenAI/OpenRouter SDK errors, plus `_should_fallback()` and `_consume_stream()` helpers used by `run.py`
  - `run.py` — `run_agent()`: one turn of streaming + tool-call execution, loops until plain-text reply. Hard-caps at `MAX_TOOL_CALLS_PER_TURN` (10): a soft system warning lands two calls before the cap, and on cap the next stream is issued with `tools=[]` so the model is forced to plain text. Rebuilds the system message every iteration to splice in live `time` + `notes` sections.
  - `loop.py` — `main()`: interactive REPL. Slash commands (`/context`, `/clear`, `/resume`) are intercepted before user input reaches the model; see `commands/`. After each successful turn the new tail of `messages` is written to the session log.
  - `session_log.py` — `SessionLog`: append-only Markdown writer (lazy — file is created on first write, not at init, so empty sessions leave no stub) and `parse_session_file()` (rebuilds an OpenAI-format message list, tolerates a truncated trailing section). Files live in a gitignored `sessions/` directory at repo root, parallel to `memory/`.
  - `test/` — pytest tests for the above
- **tools/** — Tool package. Each tool lives in its own subpackage with three files: implementation, `mcp.py` (FastMCP wrapper + OpenAI schema + dispatch), and tests. Named `tools/` (not `mcp/`) to avoid shadowing the `mcp` PyPI package that fastmcp depends on.
  - `calculator/` — Math expression evaluator (`calculator.py`, `mcp.py`, `calculator_test.py`)
  - `math/` — Math functions: sqrt, exp, ln (`math_funcs.py`, `mcp.py`, `math_test.py`)
  - `time/` — Current date/time (`time.py`, `mcp.py`, `time_test.py`). Also exposes `refresh_session_time()` and `render_prompt_section()`: a session timestamp is auto-injected into the system prompt every turn (seeded on first user turn, bumped with a "earlier timestamps are stale" notice once it goes >1h old) so the model has temporal context without needing to call the tool.
  - `notes/` — Persistent freeform notes with optional auto-expiry; auto-injected into the system prompt every turn (`notes.py`, `mcp.py`, `notes_test.py`). Notes are stored as Markdown files in a gitignored `memory/` directory at repo root.
  - `weather/` — Current weather via Open-Meteo, no API key (`weather.py`, `mcp.py`, `weather_test.py`) — real network call that can time out or fail
  - `web_search/` — Web search with provider fallback chain Tavily → Brave → DuckDuckGo (`web_search.py`, `providers.py`, `mcp.py`, `web_search_test.py`). Providers without API keys are silently filtered at startup; per-call fallback fires on auth/rate-limit/5xx/timeout/network errors. Empty result lists do **not** trigger fallback. Each step logs to stderr.
  - `web_fetch/` — Download a URL and return the main body as Markdown via `trafilatura` (`web_fetch.py`, `mcp.py`, `web_fetch_test.py`). 15s timeout, 5 MB body cap, 50 000-char output cap. Returns `{"error": ...}` JSON, never raises.
  - `web_research/` — Composes `web_search` + `web_fetch` + a summariser LLM call into one focused answer with cited sources (`web_research.py`, `mcp.py`, `web_research_test.py`). Summariser uses `SUMMARIZE_MODELS` (separate fallback chain). On total failure the original search snippets are surfaced so the calling agent can recover. Imports `agent.client` lazily to avoid an import cycle through `tools/__init__.py`.
  - Each subpackage's `__init__.py` re-exports `OPENAI_SCHEMA`, `dispatch`, and `mcp` from `.mcp`
  - `server.py` — FastMCP server registering all tool subpackages
  - `__init__.py` — Re-exports `TOOL_SCHEMAS` and `TOOL_FUNCTIONS` for the agent package
- **commands/** — REPL slash commands. Each command lives in its own subpackage (mirroring `tools/`). `commands/__init__.py` exposes `COMMANDS: dict[str, Callable[[Context, str], None]]` and the `Context` dataclass (`messages`, `session_log`, `sessions_root`) that `loop.py` constructs and passes to commands. Commands may rebind `ctx.session_log`, so they must read it through `ctx` rather than capturing a reference at import time.
  - `clear/` — `/clear`: drops `messages[1:]`, closes the current session log, mints a new one. Old file is left on disk.
  - `context/` — `/context`: prints session metrics (file, user-turn count, tool-call count, message count, approx char count). Token usage deferred.
  - `resume/` — `/resume <filename>`: closes the current log, parses the target file, extends `messages` with its history, re-opens the target in append mode so the resumed session continues writing back to the same file.
- **Models**: listed in `models/chat.txt` (must support tool calling) and `models/summarize.txt` (used by `web_research`). Preferred first; later entries are fallbacks.
