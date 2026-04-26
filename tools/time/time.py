import json
from datetime import datetime, timedelta


def _format_utc_offset(now: datetime) -> str:
    offset = now.utcoffset()
    total_minutes = int(offset.total_seconds() // 60) if offset else 0
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    if minutes:
        return f"UTC{sign}{hours}:{minutes:02d}"
    return f"UTC{sign}{hours}"


def get_current_time() -> str:
    """Return the current local date, time, and UTC offset."""
    now = datetime.now().astimezone()
    return json.dumps({
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": _format_utc_offset(now),
    })


# --- Session timestamp injection ----------------------------------------------
#
# The agent injects the current time into the system prompt every turn so the
# model has temporal context without needing to call the time tool. To keep the
# prompt stable within a session we only refresh the stored timestamp once it
# is more than `_STALE_AFTER` old; on refresh we flag the section so the model
# sees an explicit "earlier timestamps are now stale" notice.

_STALE_AFTER = timedelta(hours=1)
_session: dict = {"last_sent": None, "was_refresh": False}


def refresh_session_time(now: datetime | None = None) -> None:
    """Initialise or refresh the session timestamp. Call once per user turn."""
    current = now if now is not None else datetime.now().astimezone()
    last: datetime | None = _session["last_sent"]
    if last is None:
        _session["last_sent"] = current
        _session["was_refresh"] = False
    elif current - last > _STALE_AFTER:
        _session["last_sent"] = current
        _session["was_refresh"] = True


def render_prompt_section() -> str:
    """Return a markdown section with the session timestamp, or '' if not set."""
    last: datetime | None = _session["last_sent"]
    if last is None:
        return ""
    stamp = last.strftime("%Y-%m-%d %H:%M:%S")
    tz = _format_utc_offset(last)
    lines = [
        "---",
        "",
        "## Current time",
        "",
        f"It is currently {stamp} ({tz}).",
    ]
    if _session["was_refresh"]:
        lines += [
            "",
            "(This timestamp was refreshed; any earlier time mentioned in this "
            "conversation is now stale — use this value.)",
        ]
    return "\n".join(lines)


def _reset_session_for_tests() -> None:
    _session["last_sent"] = None
    _session["was_refresh"] = False