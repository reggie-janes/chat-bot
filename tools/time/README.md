# Time

MCP server that returns the current local date, time, and UTC offset.

## Tool

**Name:** `get_current_time` (OpenAI) / `get_current_time_tool` (MCP)

**Parameters:** none.

**Returns:** JSON string `{"current_time": "YYYY-MM-DD HH:MM:SS", "timezone": "UTC±H[:MM]"}`.

## Examples

```
get_current_time()
-> {"current_time": "2026-04-24 20:45:12", "timezone": "UTC+2"}

get_current_time()
-> {"current_time": "2026-04-24 14:15:00", "timezone": "UTC-5:30"}
```

## Behaviour

- `current_time` is the local wall-clock time on the host running the MCP server, not the user's time.
- `timezone` is formatted without leading zeros on the hour (`UTC+2`, not `UTC+02:00`). The minutes segment is included only when the offset is not a whole hour.

## Files

- `time.py` — pure function `get_current_time() -> str` plus `_format_utc_offset` helper
- `mcp.py` — FastMCP wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `time_test.py` — pytest cases
