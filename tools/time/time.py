import json
from datetime import datetime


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