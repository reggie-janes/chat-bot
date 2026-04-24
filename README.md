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

Optional: edit `models.txt` to change which models (and in what order) are tried on rate-limit / quota errors.

### Install dependencies

```bash
uv sync
```

## Running

```bash
uv run python main.py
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
├── main.py               Entry point — `python main.py`
├── models.txt            Fallback-ordered list of OpenRouter model IDs
├── agent/
│   ├── __init__.py       Re-exports main()
│   ├── client.py         Loads .env and models.txt, builds OpenAI client, exposes MODELS/SYSTEM_PROMPT
│   ├── system_prompt.md  System prompt text
│   ├── errors.py         Human-readable OpenAI/OpenRouter error formatting
│   ├── run.py            run_agent(): one streaming turn + tool-call execution
│   ├── loop.py           main(): interactive REPL
│   └── test/             Pytest tests for the agent package
├── tools/
│   ├── __init__.py       Re-exports TOOL_SCHEMAS and TOOL_FUNCTIONS
│   ├── server.py         FastMCP server (mounts all tool subpackages)
│   ├── calculator/
│   │   ├── __init__.py   Re-exports OPENAI_SCHEMA, dispatch, mcp
│   │   ├── calculator.py Implementation
│   │   ├── mcp.py        FastMCP wrapper + OpenAI schema
│   │   └── calculator_test.py
│   ├── time/
│   │   ├── __init__.py
│   │   ├── time.py
│   │   ├── mcp.py
│   │   └── time_test.py
│   ├── todo/
│   │   ├── __init__.py
│   │   ├── todo.py
│   │   ├── mcp.py
│   │   └── todo_test.py
│   └── weather/
│       ├── __init__.py
│       ├── weather.py     Calls Open-Meteo (network, no API key)
│       ├── mcp.py
│       └── weather_test.py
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

### Model fallback

Free OpenRouter models frequently hit rate-limit (429) or quota (402) errors. The agent reads `models.txt` (one model ID per line, `#` starts a comment) and tries them in order. If one returns a retryable error — either before streaming starts or mid-stream — the agent re-sends the same conversation history to the next model. Chat Completions is stateless, so the next model has no idea it's a continuation.

## Available Tools

| Tool | Description |
|------|-------------|
| `calculator` | Evaluates math expressions (`2 + 2`, `3.14 * 10**2`) |
| `get_current_time` | Returns the current date and time |
| `manage_todo` | Add, list, or remove items from an in-memory todo list |
| `get_weather` | Current weather for a city via Open-Meteo (real network call — may be slow or fail) |

## Adding Your Own Tools

1. Create a new subfolder `tools/yourtool/` with an `__init__.py` that re-exports `OPENAI_SCHEMA`, `dispatch`, and `mcp` from `.mcp`
2. Add `tools/yourtool/yourtool.py` with a function that returns a JSON string
3. Add `tools/yourtool/mcp.py` with the FastMCP `@mcp.tool()` wrapper, `OPENAI_SCHEMA`, and `dispatch`
4. Add `tools/yourtool/yourtool_test.py` with tests
5. Register the tool in `tools/server.py` and `tools/__init__.py` (schemas + functions)

The agent will pick it up automatically — no changes to the `agent/` package needed.
