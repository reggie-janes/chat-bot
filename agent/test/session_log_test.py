import re

from ..session_log import SessionLog, parse_session_file


def test_create_new_filename(tmp_path):
    log = SessionLog.create_new(tmp_path)
    assert log.path.parent == tmp_path
    assert re.match(
        r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z_[0-9a-f]{8}\.md$",
        log.path.name,
    )


def test_create_new_is_lazy_no_file_until_first_append(tmp_path):
    log = SessionLog.create_new(tmp_path)
    log.close()
    assert not log.path.exists(), "empty session must not leave a stub on disk"


def test_first_append_writes_header(tmp_path):
    log = SessionLog.create_new(tmp_path)
    log.append_user("hi", "2026-04-27T10:00:00")
    log.close()
    assert log.path.read_text().startswith(f"# Session {log.path.stem}\n")


def test_open_existing_appends_no_duplicate_header(tmp_path):
    log = SessionLog.create_new(tmp_path)
    log.append_user("hello", "2026-04-27T14:30:00")
    log.close()

    again = SessionLog.open_existing(log.path)
    again.append_user("world", "2026-04-27T14:31:00")
    again.close()

    text = log.path.read_text()
    assert text.count("# Session ") == 1
    assert "hello" in text
    assert "world" in text


def test_round_trip_user_assistant_tool(tmp_path):
    log = SessionLog.create_new(tmp_path)
    messages = [
        {"role": "user", "content": "what's 2+2?", "_ts": "2026-04-27T10:00:00"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "calculator", "arguments": '{"expr":"2+2"}'},
                }
            ],
            "_ts": "2026-04-27T10:00:01",
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": "4",
            "_ts": "2026-04-27T10:00:02",
        },
        {"role": "assistant", "content": "Four.", "_ts": "2026-04-27T10:00:03"},
    ]

    log.append_user(messages[0]["content"], messages[0]["_ts"])
    log.append_assistant(
        messages[1]["content"], messages[1]["tool_calls"], messages[1]["_ts"]
    )
    log.append_tool(
        messages[2]["tool_call_id"], "calculator", messages[2]["content"], messages[2]["_ts"]
    )
    log.append_assistant(messages[3]["content"], None, messages[3]["_ts"])
    log.close()

    parsed = parse_session_file(log.path)
    assert parsed == messages


def test_round_trip_assistant_with_content_and_tool_calls(tmp_path):
    log = SessionLog.create_new(tmp_path)
    msg = {
        "role": "assistant",
        "content": "Let me check.",
        "tool_calls": [
            {
                "id": "c1",
                "type": "function",
                "function": {"name": "weather", "arguments": '{"city":"berlin"}'},
            }
        ],
        "_ts": "2026-04-27T10:00:00",
    }
    log.append_assistant(msg["content"], msg["tool_calls"], msg["_ts"])
    log.close()

    parsed = parse_session_file(log.path)
    assert parsed == [msg]


def test_round_trip_system_note(tmp_path):
    log = SessionLog.create_new(tmp_path)
    log.append_system_note("Tool budget exhausted.", "2026-04-27T10:00:00")
    log.close()

    parsed = parse_session_file(log.path)
    assert parsed == [
        {
            "role": "system",
            "content": "Tool budget exhausted.",
            "_ts": "2026-04-27T10:00:00",
        }
    ]


def test_tool_content_with_triple_backticks(tmp_path):
    """Tool results may contain markdown with 3-backtick fences; the 4-backtick
    outer fence must round-trip them cleanly."""
    log = SessionLog.create_new(tmp_path)
    payload = "Some result\n```python\nx = 1\n```\nmore text"
    log.append_tool("call_1", "web_fetch", payload, "2026-04-27T10:00:00")
    log.close()

    parsed = parse_session_file(log.path)
    assert parsed[0]["content"] == payload


def test_truncated_trailing_section_dropped(tmp_path):
    """An ungraceful exit may leave the last section without its closing fence.
    Earlier complete sections must still parse."""
    log = SessionLog.create_new(tmp_path)
    log.append_user("hello", "2026-04-27T10:00:00")
    log.close()

    # Append a half-written tool section (no closing fence)
    with open(log.path, "a") as f:
        f.write("\n## [2026-04-27T10:00:01] tool call_x weather\n````\n{partial")

    parsed = parse_session_file(log.path)
    assert parsed == [
        {"role": "user", "content": "hello", "_ts": "2026-04-27T10:00:00"}
    ]


def test_multiline_user_content(tmp_path):
    log = SessionLog.create_new(tmp_path)
    log.append_user("line one\nline two\n\nline four", "2026-04-27T10:00:00")
    log.close()

    parsed = parse_session_file(log.path)
    assert parsed[0]["content"] == "line one\nline two\n\nline four"


def test_header_only_file_parses_to_empty_list(tmp_path):
    """A pre-existing file with just the header (no user/assistant turns yet)
    should parse cleanly to an empty message list."""
    p = tmp_path / "header_only.md"
    p.write_text("# Session header_only\n")
    assert parse_session_file(p) == []
