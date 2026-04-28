import json
import re
from datetime import datetime, timedelta, timezone

from .time import (
    _format_utc_offset,
    _reset_session_for_tests,
    get_current_time,
    refresh_session_time,
    render_prompt_section,
)

UTC = timezone.utc


def test_returns_current_time():
    result = json.loads(get_current_time())
    assert "current_time" in result
    datetime.strptime(result["current_time"], "%Y-%m-%d %H:%M:%S")


def test_time_format():
    result = json.loads(get_current_time())
    parts = result["current_time"].split(" ")
    assert len(parts) == 2
    assert len(parts[0].split("-")) == 3
    assert len(parts[1].split(":")) == 3


def test_returns_timezone():
    result = json.loads(get_current_time())
    assert "timezone" in result
    assert re.fullmatch(r"UTC[+-]\d{1,2}(:\d{2})?", result["timezone"])


def _at_offset(hours: float) -> datetime:
    tz = timezone(timedelta(hours=hours))
    return datetime(2026, 4, 21, 12, 0, 0, tzinfo=tz)


def test_offset_with_minutes():
    assert _format_utc_offset(_at_offset(1.5)) == "UTC+1:30"


def test_offset_negative_whole_hours():
    assert _format_utc_offset(_at_offset(-2)) == "UTC-2"


def test_offset_utc():
    assert _format_utc_offset(_at_offset(0)) == "UTC+0"


def test_offset_negative_with_minutes():
    assert _format_utc_offset(_at_offset(-3.5)) == "UTC-3:30"


def test_render_returns_empty_before_refresh():
    _reset_session_for_tests()
    assert render_prompt_section() == ""


def test_first_refresh_seeds_without_stale_notice():
    _reset_session_for_tests()
    refresh_session_time(now=datetime(2026, 4, 26, 10, 0, 0, tzinfo=UTC))
    section = render_prompt_section()
    assert "2026-04-26 10:00:00" in section
    assert "UTC+0" in section
    assert "stale" not in section


def test_refresh_within_hour_keeps_existing_timestamp():
    _reset_session_for_tests()
    refresh_session_time(now=datetime(2026, 4, 26, 10, 0, 0, tzinfo=UTC))
    refresh_session_time(now=datetime(2026, 4, 26, 10, 59, 0, tzinfo=UTC))
    section = render_prompt_section()
    assert "10:00:00" in section
    assert "10:59:00" not in section
    assert "stale" not in section


def test_refresh_after_one_hour_bumps_with_stale_notice():
    _reset_session_for_tests()
    refresh_session_time(now=datetime(2026, 4, 26, 10, 0, 0, tzinfo=UTC))
    refresh_session_time(now=datetime(2026, 4, 26, 11, 30, 0, tzinfo=UTC))
    section = render_prompt_section()
    assert "11:30:00" in section
    assert "10:00:00" not in section
    assert "stale" in section
