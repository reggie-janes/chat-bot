# Tools

The `tools/` package holds every tool the agent can call. Each tool is a small subpackage with a fixed shape.

## Why the folder is `tools/`, not `mcp/`

`fastmcp` depends on the `mcp` package from PyPI. Naming our package `mcp/` would shadow that dependency and break imports. `tools/` avoids the clash.

## The two surfaces

Every tool is exposed in two ways:

1. **In-process to the agent.** Each subpackage exports an OpenAI tool schema (`OPENAI_SCHEMA`) and a `dispatch(args) -> str` function. The agent calls `dispatch` directly — no MCP is involved in the REPL path.
2. **As an MCP server.** Each subpackage also exports a `FastMCP` instance (`mcp`) with an `@mcp.tool()`-decorated wrapper. `tools/server.py` mounts all of them under one parent server, so an external MCP client (Claude Desktop, an MCP-aware editor, etc.) can use the exact same tools.

Both surfaces call the same underlying implementation function, so behaviour is identical.

## Per-tool file layout

Every subpackage follows the same three-file pattern:

```
tools/<tool>/
├── __init__.py       re-exports OPENAI_SCHEMA, dispatch, mcp from .mcp
├── <tool>.py         implementation — pure function returning a JSON string
├── mcp.py            FastMCP @mcp.tool() wrapper, OPENAI_SCHEMA, dispatch()
├── <tool>_test.py    pytest cases
└── README.md         tool docs (parameters, return shape, examples)
```

### `<tool>.py`

A plain Python function. Returns a JSON **string** (not a dict), because that is what the OpenAI tool-calling protocol expects to go back as a `role: "tool"` message. All failure modes are returned as `{"error": "..."}` JSON — the function does not raise for expected errors.

### `mcp.py`

Three exports:

- `mcp = FastMCP("<name>")` plus an `@mcp.tool()`-decorated wrapper that calls the implementation.
- `OPENAI_SCHEMA: ChatCompletionFunctionToolParam` — the tool schema the agent hands to the model.
- `dispatch(args: dict) -> str` — called by `execute_tool_call` in `agent/run.py`. It pulls the arguments out of `args` and calls the implementation.

### `__init__.py`

Re-exports `OPENAI_SCHEMA`, `dispatch`, and `mcp` from `.mcp` so the parent package can import them cleanly.

## Wiring into the agent

Two files in `tools/` register each subpackage:

- **`tools/__init__.py`** builds two parallel structures used by `agent/run.py`:
  - `TOOL_SCHEMAS: list[ChatCompletionFunctionToolParam]` — every schema, sent to the model on every request.
  - `TOOL_FUNCTIONS: dict[str, Callable]` — lookup table from tool **name** (the `function.name` in the schema, e.g. `"calculator"`) to the subpackage's `dispatch` function.
- **`tools/server.py`** mounts every tool's `FastMCP` instance onto a parent `FastMCP("todo-agent")` — this is what `uv run fastmcp run tools/server.py` serves.

## Adding a new tool

1. Create `tools/yourtool/`.
2. Add `yourtool.py` with the implementation (pure function, returns a JSON string).
3. Add `mcp.py` with the FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch`.
4. Add `__init__.py` that re-exports `OPENAI_SCHEMA`, `dispatch`, `mcp` from `.mcp`.
5. Add `yourtool_test.py` with tests.
6. Add a `README.md` describing the tool (use the existing four as templates).
7. Register it in both:
   - `tools/__init__.py` — add to `TOOL_SCHEMAS` and `TOOL_FUNCTIONS` (using the `function.name` from your schema as the dict key).
   - `tools/server.py` — import the `mcp` instance and `mcp.mount("yourtool", yourtool_mcp)`.

The agent package needs no changes — it reads the registered schemas/functions at import time.

## Current tools

See each subpackage's README for the full parameter / return shape and examples.

| Tool | OpenAI name | Description | README |
|------|-------------|-------------|--------|
| Calculator | `calculator` | Evaluate math expressions. | [tools/calculator](../tools/calculator/README.md) |
| Math | `math` | Apply a math function (sqrt, exp, ln) to a number. | [tools/math](../tools/math/README.md) |
| Time | `get_current_time` | Current local date, time, and UTC offset. Also auto-injects a session timestamp into the system prompt. | [tools/time](../tools/time/README.md) |
| Notes | `manage_notes` | Add / list / replace / remove persistent freeform notes (with optional TTL); auto-injected into the system prompt. | [tools/notes](../tools/notes/README.md) |
| Weather | `get_weather` | Current weather for a city via Open-Meteo (network call). | [tools/weather](../tools/weather/README.md) |
| Web search | `web_search` | Search the web via Tavily → Brave → DuckDuckGo fallback chain. | [tools/web_search](../tools/web_search/README.md) |
| Web fetch | `web_fetch` | Download a URL and return its main body as Markdown. | [tools/web_fetch](../tools/web_fetch/README.md) |
| Web research | `web_research` | Search + fetch + summarise multiple pages into one focused answer. Uses `models/summarize.txt` for the internal summariser call. | [tools/web_research](../tools/web_research/README.md) |
