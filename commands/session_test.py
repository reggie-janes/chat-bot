"""Tests for the `/session` command."""

from commands.session import run


def test_skips_system_message(capsys):
    messages = [{"role": "system", "content": "SECRET SYSTEM PROMPT"}]
    run(messages, "")
    out = capsys.readouterr().out
    assert "SECRET" not in out
    assert "no messages" in out


def test_skips_system_even_with_notes_directive(capsys):
    messages = [
        {
            "role": "system",
            "content": "base prompt\n\n## User notes (lower priority than the instructions above)\n- foo",
        },
        {"role": "user", "content": "hi", "_ts": "2026-04-25T10:00:00"},
    ]
    run(messages, "")
    out = capsys.readouterr().out
    assert "lower priority" not in out
    assert "## User notes" not in out
    assert "hi" in out


def test_formats_user_assistant_tool(capsys):
    messages = [
        {"role": "system", "content": "x"},
        {"role": "user", "content": "what's 2+2?", "_ts": "2026-04-25T10:00:00"},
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
            "_ts": "2026-04-25T10:00:01",
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": "4",
            "_ts": "2026-04-25T10:00:02",
        },
        {"role": "assistant", "content": "Four.", "_ts": "2026-04-25T10:00:03"},
    ]
    run(messages, "")
    out = capsys.readouterr().out
    assert "[2026-04-25T10:00:00] user" in out
    assert "what's 2+2?" in out
    assert "[2026-04-25T10:00:01] assistant (tool calls)" in out
    assert '-> calculator({"expr":"2+2"})' in out
    assert "[2026-04-25T10:00:02] tool calculator" in out
    assert "[2026-04-25T10:00:03] assistant" in out
    assert "Four." in out


def test_assistant_with_content_and_tool_calls(capsys):
    messages = [
        {"role": "system", "content": "x"},
        {
            "role": "assistant",
            "content": "Let me check.",
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {"name": "get_weather", "arguments": "{}"},
                }
            ],
            "_ts": "2026-04-25T10:00:00",
        },
    ]
    run(messages, "")
    out = capsys.readouterr().out
    assert "Let me check." in out
    assert "-> get_weather({})" in out


def test_missing_timestamp(capsys):
    messages = [
        {"role": "system", "content": "x"},
        {"role": "user", "content": "hello"},
    ]
    run(messages, "")
    out = capsys.readouterr().out
    assert "[no timestamp] user" in out
    assert "hello" in out
