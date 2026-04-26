# Model Fallback

Free OpenRouter models frequently return rate-limit (429) or quota (402) errors. To keep the REPL usable, the agent reads an ordered list of models and walks down it when a model fails.

## `models/`

Two files, one per role:

- `models/chat.txt` — main agent fallback chain (must support OpenAI-compatible tool calling). Exposed as `agent.client.CHAT_MODELS`.
- `models/summarize.txt` — summariser fallback chain used by `tools/web_research`. Tool calling is not required. Exposed as `agent.client.SUMMARIZE_MODELS`.

Both files share the same format:

- One model ID per line.
- `#` starts a comment (whole-line or trailing).
- Blank lines are ignored.
- The **first** line is the preferred model. Later lines are fallbacks, tried in order.

Loaded by `agent/client.py` → `load_models(path)`. If a file is missing or contains no model IDs, the process exits with a clear error.

## Which errors trigger a fallback

Defined in `agent/run.py`:

```python
_FALLBACK_STATUSES = {402, 408, 429, 500, 502, 503, 504}

def _should_fallback(e: openai.APIStatusError) -> bool:
    return isinstance(e, openai.RateLimitError) or e.status_code in _FALLBACK_STATUSES
```

| Status | Meaning |
|--------|---------|
| 402 | Quota / payment required (OpenRouter uses this for daily free-tier limits) |
| 408 | Request timeout |
| 429 | Rate limited |
| 500–504 | Provider-side errors |

Other errors (e.g. 401 auth, 400 bad request) are **not** retried — they are raised out of `_stream_with_fallback` to the REPL error handler.

## Two cases

### Pre-stream error

If `client.chat.completions.create(...)` raises before any tokens arrive, the fallback is silent — the user sees nothing and `_stream_with_fallback` moves to the next model.

### Mid-stream error

If the stream raises while being iterated (e.g. the provider drops the connection partway through a response), the user has already seen some tokens. Before retrying, the agent prints:

```
[!] <failed-model>: <human-readable reason> — switching to <next-model>
```

This matters because otherwise the on-screen text would just stop mid-sentence with no explanation. The next model re-answers the same request from scratch — Chat Completions is stateless, so it has no idea it's a continuation.

## Why re-sending the same history is safe

`_stream_with_fallback` only appends the assistant message to `messages` **after** a stream completes successfully. A failed attempt leaves `messages` untouched, so retrying with a different model sends exactly the same input — no half-written assistant messages, no duplicated tool calls.

## When every model fails

If every model in `models/chat.txt` raises a retryable error, the last error is re-raised. It's caught in `agent/loop.py`, the user's turn is rolled back (including any partial tool messages), and `format_api_error` prints a human-readable line.

## Tuning

To change which models are tried, edit `models/chat.txt` (or `models/summarize.txt` for the `web_research` summariser). The most common changes:

- **Prefer a different model:** move it to the top.
- **Disable a model temporarily:** prefix the line with `#`.
- **Add a paid model as a last-resort fallback:** append it at the bottom — it will only be hit if every earlier free model has already failed on the current turn.
