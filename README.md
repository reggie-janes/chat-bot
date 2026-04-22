# AI Tool-Using Agent

An educational Python project that demonstrates how AI agents use tools. Built with OpenRouter (OpenAI-compatible API) and a free Llama model.

The agent runs an interactive chat loop where the model can call tools (calculator, clock, todo list) autonomously using a ReAct-style loop.

## Prerequisites

- [Docker](https://www.docker.com/products/docker-desktop/) installed and running
- An [OpenRouter](https://openrouter.ai/) account and API key (free tier works)

## Setup

### VS Code

1. Install the [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) extension
2. Open this folder in VS Code
3. When prompted "Reopen in Container", click it — or run **Dev Containers: Reopen in Container** from the command palette (`Ctrl+Shift+P`)
4. Wait for the container to build (first time takes a minute)

### PyCharm

1. Open this folder in PyCharm
2. Go to **Settings > Build, Execution, Deployment > Docker** and configure your Docker connection
3. Go to **Settings > Project > Python Interpreter > Add Interpreter > On Docker**
4. Select **Dev Container** and point to the `devcontainer.json` in `.devcontainer/`
5. Apply and wait for the container to build

### Configure environment

Inside the dev container terminal:

```bash
cp .env.example .env
```

Edit `.env` and paste your OpenRouter API key:

```
OPENROUTER_API_KEY=sk-or-v1-...
```

### Install dependencies

```bash
uv sync
```

## Running

```bash
uv run python -m agent
```

### Run tests

```bash
uv run pytest
```

### Start MCP server

```bash
uv run fastmcp run tools/server.py
```

Then chat with the agent. Try:

- `What time is it?`
- `What is 1234 * 5678?`
- `Add "buy milk" to my todo list`
- `What's on my todo list?`

Type `quit` to exit.

## Project Structure

```
├── agent/
│   ├── __init__.py       Re-exports main()
│   ├── __main__.py       Entry point — `python -m agent`
│   ├── client.py         Loads .env, builds OpenAI client, exposes MODEL/SYSTEM_PROMPT
│   ├── system_prompt.md  System prompt text
│   ├── errors.py         Human-readable OpenAI/OpenRouter error formatting
│   ├── run.py            run_agent(): one streaming turn + tool-call execution
│   ├── loop.py           main(): interactive REPL
│   └── test/             Pytest tests for the agent package
├── tools/
│   ├── __init__.py       Re-exports TOOL_SCHEMAS and TOOL_FUNCTIONS
│   ├── calculator.py     Calculator implementation
│   ├── calculator_mcp.py FastMCP wrapper
│   ├── calculator_test.py Tests
│   ├── time.py           Current time implementation
│   ├── time_mcp.py       FastMCP wrapper
│   ├── time_test.py      Tests
│   ├── todo.py           Todo list implementation
│   ├── todo_mcp.py       FastMCP wrapper
│   ├── todo_test.py      Tests
│   └── server.py         FastMCP server (all tools)
├── pyproject.toml        Project config and dependencies
├── .env.example          Template for API key
└── .devcontainer/
    └── devcontainer.json Dev container configuration
```

> Note: the tool package is named `tools/` (not `mcp/`) to avoid shadowing the `mcp` PyPI package, which is a transitive dependency of `fastmcp`.

## How It Works

1. User sends a message
2. The message (plus tool schemas) is sent to the model via OpenRouter
3. If the model returns **tool calls** — the agent executes them locally and sends results back to the model (loop)
4. If the model returns **text** — it's printed as the response

This is the core pattern behind AI agents like Claude Code, ChatGPT plugins, and similar systems.

## Available Tools

| Tool | Description |
|------|-------------|
| `calculator` | Evaluates math expressions (`2 + 2`, `3.14 * 10**2`) |
| `get_current_time` | Returns the current date and time |
| `manage_todo` | Add, list, or remove items from an in-memory todo list |

## Adding Your Own Tools

1. Create `tools/yourtool.py` with a function that returns a JSON string
2. Create `tools/yourtool_mcp.py` with a FastMCP `@mcp.tool()` wrapper
3. Create `tools/yourtool_test.py` with tests
4. Register the tool in `tools/server.py` and `tools/__init__.py` (schemas + functions)

The agent will pick it up automatically — no changes to the `agent/` package needed.
