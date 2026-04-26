"""Pure helpers used by the notes module: time, ids, slugs, expiry parsing."""

import re
import secrets
from datetime import datetime, timedelta, timezone

_ID_LEN = 8
_DURATION_RE = re.compile(r"^\s*(\d+)\s*([smhdw])\s*$")
_DURATION_UNITS = {
    "s": "seconds",
    "m": "minutes",
    "h": "hours",
    "d": "days",
    "w": "weeks",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _gen_id() -> str:
    return secrets.token_hex(_ID_LEN // 2)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:30].rstrip("-")


def _parse_duration(s: str) -> timedelta:
    m = _DURATION_RE.match(s)
    if not m:
        raise ValueError(
            f"Bad duration {s!r}; expected like '30m', '2h', '3d', '1w'"
        )
    n, unit = int(m.group(1)), m.group(2)
    return timedelta(**{_DURATION_UNITS[unit]: n})


def _parse_iso(s: str) -> datetime:
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _resolve_expiry(expires_in: str, expires_at: str) -> datetime | None:
    if expires_in and expires_at:
        raise ValueError("Use expires_in OR expires_at, not both")
    if expires_in:
        return _now() + _parse_duration(expires_in)
    if expires_at:
        return _parse_iso(expires_at)
    return None
