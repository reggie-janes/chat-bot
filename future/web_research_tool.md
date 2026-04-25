# Idea: summarizing variant of `web_fetch` (a.k.a. `web_research`)

## What we have today

`tools/web_fetch/` downloads a URL and returns the main-body Markdown via
trafilatura. The output is capped at 50 000 characters; everything past that
is truncated. The calling model has to read the whole thing and pull out
what it needs.

`tools/web_search/` returns the standard `{title, url, snippet}` list.

Neither tool calls an LLM internally.

## The idea

Mirror what Claude Code's built-in `WebFetch` does: take an extra `prompt`
parameter and run a second LLM call inside the tool to extract / summarise
exactly what the caller asked for. The caller gets a focused answer instead
of 10–50 KB of page content.

## Why we deferred it

- Free OpenRouter Llama models we use as the agent's main brain already have
  ~128 k context. They can handle 50 KB pages without help.
- Adding a sub-LLM doubles latency, doubles rate-limit pressure, and adds
  another failure mode (summariser down, summariser hallucinates, summariser
  drops the detail the main model needed).
- It's also harder to debug: when the main model gets a wrong answer, you
  now have to ask whether the page was wrong, the summariser dropped it, or
  the main model misread the summary.
- Educationally, the simpler tool teaches "tool-call → fetch → extract"
  cleanly. The summarising version is really a small agent inside a tool,
  which muddies the lesson.
- If the only concern is payload size, the cheaper fix is to shrink
  `_MAX_OUTPUT_CHARS` (50 000 → 15 000). No new infra.

## When it would actually become worth doing

- If we start using a small-context model (e.g. a Gemma-style 8 k window) as
  the main brain, raw page dumps will overflow and a summariser earns its
  keep.
- If we add a multi-step research workflow ("search → fetch top 3 → reason")
  where reading three 50 KB pages in the main loop is genuinely expensive.
- If users start hitting OpenRouter rate limits because of fetch payload
  size on the main loop.

## Two possible shapes

### Shape A — extra `prompt` param on existing `web_fetch`

```python
def fetch(url: str, prompt: str | None = None) -> str: ...
```

If `prompt` is `None`, behave exactly as today. If `prompt` is set, fetch
the page, then ask a small/cheap model "given this page, answer: <prompt>"
and return the answer.

- Pro: minimal API surface change. Backwards-compatible.
- Con: one tool now has two very different cost / latency profiles. Hard
  to reason about budget. The schema description has to teach the model
  when to pass `prompt` and when not to.

### Shape B — new `web_research` tool that composes the others

```python
def research(query: str, prompt: str, n: int = 3) -> str:
    results = web_search.search(query, max_results=n)
    pages   = [web_fetch.fetch(r.url) for r in results]
    return summarise(prompt, pages)
```

`web_fetch` and `web_search` stay simple and honest; `web_research` is the
"tool that's actually an agent" and is named accordingly.

- Pro: each tool has one job. Easier to reason about. The model picks
  `web_research` when it wants synthesis, `web_search` + `web_fetch` when
  it wants raw material.
- Con: more code. Three tools instead of two.

**Lean toward B** if/when we do this. The "summariser inside a fetch tool"
shape is a leaky abstraction — it hides an LLM call behind a name that
sounds like a pure I/O operation.

## Open questions for later

- Which model does the summariser use? Same fallback chain as the main
  loop (`models.txt`)? A separate, cheaper list?
- Do we cache `(url, prompt)` → answer? Pages don't change every minute.
- Token budget for the summariser's input — do we still cap at 50 KB,
  chunk-and-stitch, or trust the cheap model's context?
- Failure mode: if the summariser fails, do we fall back to returning the
  raw extracted page? Or surface the error and let the main model retry
  without `prompt`?

## Decision for now

Keep both tools pure. Revisit when one of the trigger conditions above
actually fires.
