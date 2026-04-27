from pathlib import Path

from agent.session_log import SessionLog
from commands import Context
from commands.context.context import run


def _ctx(tmp_path, monkeypatch, messages):
    monkeypatch.chdir(tmp_path)
    log = SessionLog.create_new(Path("sessions"))
    return Context(messages=messages, session_log=log)


def test_empty_session(tmp_path, monkeypatch, capsys):
    ctx = _ctx(tmp_path, monkeypatch, [{"role": "system", "content": "x"}])
    run(ctx, "")
    out = capsys.readouterr().out
    assert "user turns:    0" in out
    assert "tool calls:    0" in out
    assert "messages:      0" in out


def test_counts_user_assistant_tool(tmp_path, monkeypatch, capsys):
    messages = [
        {"role": "system", "content": "x"},
        {"role": "user", "content": "what's 2+2?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "calc", "arguments": "{}"}},
                {"id": "c2", "type": "function", "function": {"name": "calc", "arguments": "{}"}},
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "4"},
        {"role": "tool", "tool_call_id": "c2", "content": "4"},
        {"role": "assistant", "content": "Four."},
    ]
    ctx = _ctx(tmp_path, monkeypatch, messages)
    run(ctx, "")
    out = capsys.readouterr().out
    assert "user turns:    1" in out
    assert "tool calls:    2" in out
    assert "messages:      5" in out


def test_char_count(tmp_path, monkeypatch, capsys):
    messages = [
        {"role": "system", "content": "system prompt"},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "world!"},
    ]
    ctx = _ctx(tmp_path, monkeypatch, messages)
    run(ctx, "")
    out = capsys.readouterr().out
    expected = len("system prompt") + len("hello") + len("world!")
    assert f"approx chars:  {expected}" in out


def test_prints_session_filename(tmp_path, monkeypatch, capsys):
    ctx = _ctx(tmp_path, monkeypatch, [{"role": "system", "content": "x"}])
    run(ctx, "")
    out = capsys.readouterr().out
    assert ctx.session_log.path.name in out
