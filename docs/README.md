# Documentation

Internal documentation for the tool-using agent. Start with the [project README](../README.md) for setup and running.

## Contents

- [**architecture.md**](architecture.md) — how the pieces fit together: REPL, agent loop, tool dispatch, MCP server.
- [**agent.md**](agent.md) — the `agent/` package in detail: streaming, tool-call accumulation, error handling.
- [**tools.md**](tools.md) — how tools are structured, how the two surfaces (OpenAI + MCP) relate, and how to add your own.
- [**model-fallback.md**](model-fallback.md) — how the `models/` fallback chains survive free-tier rate limits.

## Per-tool READMEs

Each tool subpackage has its own README with the tool's schema, examples, and failure modes:

- [tools/calculator](../tools/calculator/README.md)
- [tools/math](../tools/math/README.md)
- [tools/notes](../tools/notes/README.md)
- [tools/time](../tools/time/README.md)
- [tools/weather](../tools/weather/README.md)
- [tools/web_search](../tools/web_search/README.md)
- [tools/web_fetch](../tools/web_fetch/README.md)
- [tools/web_research](../tools/web_research/README.md)
