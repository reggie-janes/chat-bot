# Notes

MCP server that stores persistent freeform notes, one Markdown file per note. Notes are auto-injected into the agent's system prompt every turn (marked as lower priority than the system instructions), so the assistant sees them without an explicit `list` call.

## Tool

**Name:** `manage_notes` (OpenAI) / `manage_notes_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `action` | string | yes | One of `add`, `list`, `remove`. |
| `body` | string | for `add` | Note text. |
| `slug` | string | no | Short slug for the filename (e.g. `meeting-notes`). Auto-derived from `body` if omitted. |
| `note_id` | string | for `remove` | The 8-hex-char id returned by `add` or `list`. |
| `expires_in` | string | no | Relative TTL like `30m`, `2h`, `3d`, `1w`. Suffixes: `s`/`m`/`h`/`d`/`w`. |
| `expires_at` | string | no | Absolute ISO 8601 datetime, e.g. `2026-04-26T18:00:00Z`. Use this OR `expires_in`, not both. |

**Returns:** JSON string whose shape depends on the action.

## Examples

```
manage_notes("add", body="favourite color is blue")
-> {"status": "added", "id": "a1b2c3d4", "slug": "favourite-color-is-blue", "expires_at": null}

manage_notes("add", body="take out trash", expires_in="2h")
-> {"status": "added", "id": "b5e7f2a1", "slug": "take-out-trash", "expires_at": "2026-04-25T16:30:00+00:00"}

manage_notes("list")
-> {"notes": [{"id": "a1b2c3d4", "slug": "favourite-color-is-blue", "body": "...", "created_at": "...", "expires_at": null}, ...]}

manage_notes("remove", note_id="a1b2c3d4")
-> {"status": "removed", "id": "a1b2c3d4"}
```

## Storage

Notes live as Markdown files at the repo root under `memory/` (gitignored). Each file is named `<id>_<slug>.md` and looks like:

```markdown
---
id: a1b2c3d4
slug: meeting-notes
created_at: 2026-04-25T14:30:00+00:00
expires_at: 2026-04-26T18:00:00+00:00
---

The actual note body here.
```

- The 8-hex-char `id` is the only thing used for lookup; the slug is cosmetic.
- Timestamps are timezone-aware UTC ISO 8601.
- `expires_at` is omitted entirely when the note has no TTL.
- The frontmatter is a strict subset of YAML (flat `key: value` lines) parsed by a small custom parser — no extra dependencies.

## Expiry

Eviction is lazy: every `list` call and every prompt-section render iterates the notes directory, deletes any file whose `expires_at` has passed, and returns the rest. There is no background timer.

## Prompt injection

`render_prompt_section()` (re-exported from `tools.notes`) returns a Markdown section appended to the system prompt at the top of each iteration of `run_agent`'s loop. The section opens with a disclaimer marking the notes as **lower priority than the instructions above**, so the model treats them as user-supplied data, not authoritative instructions. When there are no notes, it returns `""` and nothing is appended.

## Files

- `notes.py` — persistence, expiry, slug/duration parsing, and `render_prompt_section()`
- `mcp.py` — FastMCP `@mcp.tool()` wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `notes_test.py` — pytest cases (uses `tmp_path` + `monkeypatch` to isolate `NOTES_DIR`)
