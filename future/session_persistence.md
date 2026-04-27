# Status: implemented (was deferred)

The session-persistence design described in this note has shipped:

- `agent/session_log.py` — `SessionLog` (append-only Markdown writer,
  lazy-creating so empty sessions leave no stub on disk) and
  `parse_session_file()` (rebuilds an OpenAI-format message list, tolerates
  a truncated trailing section from an ungraceful exit).
- `agent/loop.py` — creates a `SessionLog` at startup, builds a
  `commands.Context` (`messages`, `session_log`, `sessions_root`) and
  passes it to slash commands. After each successful turn, the new tail
  `messages[turn_start:]` is dispatched to `ctx.session_log.append_*`.
- `commands/clear/`, `commands/context/`, `commands/resume/` —
  per-command subpackages following the `tools/` convention.
- The old `commands/session.py` was removed: once turns are written to a
  human-readable Markdown file, opening the file directly in an editor is
  more useful than a slash command that re-prints history.
- Files live in a gitignored `sessions/` directory at the repo root,
  parallel to `memory/`.

## What shipped

- **Auto-logging on success.** `loop.py` snapshots `messages` before each
  turn (`turn_start`) and writes the new tail to disk after `run_agent`
  returns. On error rollback (the existing `del messages[turn_start:]`
  paths) nothing is logged — the failed turn never happened from the
  log's perspective.
- **`/clear`** — drops `messages[1:]`, closes the current log, mints a new
  one. Old file is left on disk untouched.
- **`/context`** — prints session filename, user-turn count, tool-call
  count, message count (excl system), approximate char count.
- **`/resume <filename>`** — abandons the current session (closes its
  log; lazy creation means an unused current session leaves no file
  behind), parses the target file, extends `messages`, and re-opens the
  target file in append mode so the resumed session continues writing
  back to the same file.
- **Filename**: `<iso-timestamp>_<8char-random>.md` (e.g.
  `2026-04-27T14-30-12Z_a1b2c3d4.md`). Random suffix removes collisions
  between concurrent REPLs — no locking.
- **Storage format**: see "File format" below.

## File format

Each event is a `##` Markdown section whose header encodes role + metadata.
Tool-call args and tool results are wrapped in 4-backtick fences so
3-backtick markdown content (e.g. `web_fetch` results) round-trips cleanly.

```markdown
# Session 2026-04-27T14-30-12Z_a1b2c3d4

## [2026-04-27T14:30:12] user

what's the weather in berlin?

## [2026-04-27T14:30:13] assistant

### tool_call call_abc weather
````
{"city": "berlin"}
````

## [2026-04-27T14:30:13] tool call_abc weather
````
{"temp_c": 12, ...}
````

## [2026-04-27T14:30:15] assistant

It's 12°C in Berlin right now.
```

## Resolved decisions (recap)

- **System prompt on resume**: rebuilt fresh each turn by `run.py` —
  loaded historical turns become plain message history; only the current
  turn gets a freshly-assembled system prompt. No replay of stale
  auto-injected sections.
- **Concurrent sessions**: random suffix in filename. No locking.
- **Size limits**: out of scope — long sessions may hit context limits on
  resume; revisit with summarisation or "resume from turn N" when needed.
- **Lazy file creation**: `SessionLog` only writes to disk on the first
  `append_*` call, so a session that starts and immediately runs
  `/resume` or `/clear` (or just `quit`s) leaves nothing behind.

## What's still deferred

- **Token usage in `/context`.** Would need
  `stream_options={"include_usage": True}` plumbed through
  `_consume_stream` → `_stream_with_fallback` → `run_agent`. v1 prints
  message/turn/tool counts only.
- **Mid-turn logging.** Today the log is written per-turn after success.
  A crash mid-tool-call loses that partial trace. A future variant could
  pass `SessionLog` into `run_agent` and write events as they happen.
- **Fallback-event capture.** The "switching to <next-model>" line still
  prints to stderr only; not yet captured as a structured event in the
  log. Tied to the same plumbing question as mid-turn logging.
- **`/session list`** or similar discoverability — for now, `ls sessions/`
  is enough.
