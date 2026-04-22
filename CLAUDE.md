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
uv run python -m agent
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

- **agent/** — Agent package. Run with `python -m agent`.
  - `client.py` — loads `.env`, builds the OpenAI client, exposes `MODEL` and `SYSTEM_PROMPT`
  - `system_prompt.md` — system prompt text
  - `errors.py` — `format_api_error()` for OpenAI/OpenRouter SDK errors
  - `run.py` — `run_agent()`: one turn of streaming + tool-call execution, loops until plain-text reply
  - `loop.py` — `main()`: interactive REPL
  - `__main__.py` — entry point so `python -m agent` works
  - `test/` — pytest tests for the above
- **tools/** — Tool package. Each tool has three files: implementation, FastMCP wrapper, and tests. Named `tools/` (not `mcp/`) to avoid shadowing the `mcp` PyPI package that fastmcp depends on.
  - `calculator.py` / `calculator_mcp.py` / `calculator_test.py` — Math expression evaluator
  - `time.py` / `time_mcp.py` / `time_test.py` — Current date/time
  - `todo.py` / `todo_mcp.py` / `todo_test.py` — In-memory todo list
  - `server.py` — FastMCP server registering all tools
  - `__init__.py` — Re-exports `TOOL_SCHEMAS` and `TOOL_FUNCTIONS` for the agent package
- **Model**: `meta-llama/llama-3.1-8b-instruct:free` (free on OpenRouter, supports tool use)
