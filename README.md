# AI Tool-Using Agent

An educational Python project showing how AI agents use tools. Built on OpenRouter (OpenAI-compatible API) with free Llama / Mistral / Gemma models.

The agent runs an interactive chat loop where the model autonomously calls tools (calculator, clock, persistent notes, weather) via a ReAct-style loop. The same tools are also exposed as an MCP server for use by external MCP clients.

## Prerequisites

- [Docker](https://www.docker.com/products/docker-desktop/) installed and running
- An [OpenRouter](https://openrouter.ai/) account and API key (free tier works)

## Setup

### VS Code

1. Install the [Dev Containers](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers) extension.
2. Open this folder in VS Code.
3. When prompted **Reopen in Container**, click it — or run **Dev Containers: Reopen in Container** from the command palette (`Ctrl+Shift+P`).

### PyCharm

1. Open this folder in PyCharm.
2. **Settings > Build, Execution, Deployment > Docker** — configure your Docker connection.
3. **Settings > Project > Python Interpreter > Add Interpreter > On Docker** — select **Dev Container** and point to `.devcontainer/devcontainer.json`.

### Configure environment

Inside the dev container:

```bash
cp .env.example .env
# Edit .env and paste your OpenRouter API key
uv sync
```

## Running

```bash
uv run python main.py       # interactive chat
uv run pytest               # run tests
uv run fastmcp run tools/server.py   # start the MCP server
```

Try asking the agent:

- `What time is it?`
- `What is 1234 * 5678?`
- `Remember that my favourite color is blue`
- `What's the weather in Berlin?`

Type `quit` to exit.

## Slash commands

Every interactive session is auto-logged as Markdown to a gitignored
`sessions/` directory, so a crash, Ctrl-C, or container restart never loses
the conversation. The file is created on the first message — empty
sessions leave nothing behind.

| Command | Description |
|---------|-------------|
| `/context` | Print metrics for the current session: file, user-turn count, tool-call count, message count, approximate char count. |
| `/clear` | Drop the in-memory conversation and start a fresh session file. The old file is left on disk. |
| `/resume <filename>` | Abandon the current session and continue an older one. Future turns append back to the same file. Argument is a bare filename in `sessions/`, an ID without `.md`, or an absolute/relative path. |

## Documentation

Project internals:

- [docs/architecture.md](docs/architecture.md) — end-to-end flow of a user turn
- [docs/agent.md](docs/agent.md) — the `agent/` package (streaming, tool dispatch, error handling)
- [docs/tools.md](docs/tools.md) — how tools are structured, and how to add your own
- [docs/model-fallback.md](docs/model-fallback.md) — how the `models/` fallback chains survive free-tier rate limits

Per-tool READMEs (schema, examples, failure modes):

- [tools/calculator](tools/calculator/README.md)
- [tools/math](tools/math/README.md)
- [tools/notes](tools/notes/README.md)
- [tools/time](tools/time/README.md)
- [tools/weather](tools/weather/README.md)

The [docs index](docs/README.md) links all of these in one place.
