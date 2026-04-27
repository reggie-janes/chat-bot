from pathlib import Path

from agent.session_log import SessionLog
from commands import Context
from commands.resume.resume import _resolve, run


def _ctx(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    log = SessionLog.create_new(Path("sessions"))
    return Context(
        messages=[{"role": "system", "content": "x"}],
        session_log=log,
    )


def test_no_args_prints_usage(tmp_path, monkeypatch, capsys):
    ctx = _ctx(tmp_path, monkeypatch)
    pre_path = ctx.session_log.path
    run(ctx, "")
    assert "Usage:" in capsys.readouterr().out
    assert ctx.session_log.path == pre_path
    assert ctx.messages == [{"role": "system", "content": "x"}]


def test_missing_file(tmp_path, monkeypatch, capsys):
    ctx = _ctx(tmp_path, monkeypatch)
    pre_path = ctx.session_log.path
    run(ctx, "does_not_exist.md")
    assert "No session file" in capsys.readouterr().out
    assert ctx.session_log.path == pre_path


def test_resume_loads_messages_and_swaps_log(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    # Seed an old session file
    old = SessionLog.create_new(Path("sessions"))
    old.append_user("hello from old", "t1")
    old.append_assistant("hi", None, "t2")
    old.close()

    # Current session
    cur = SessionLog.create_new(Path("sessions"))
    ctx = Context(
        messages=[
            {"role": "system", "content": "x"},
            {"role": "user", "content": "throwaway", "_ts": "now"},
        ],
        session_log=cur,
    )

    run(ctx, old.path.name)

    out = capsys.readouterr().out
    assert "Resumed" in out
    assert ctx.session_log.path == old.path
    # System message preserved, throwaway dropped, loaded messages appended
    assert ctx.messages[0] == {"role": "system", "content": "x"}
    assert any(m.get("content") == "hello from old" for m in ctx.messages)
    assert not any(m.get("content") == "throwaway" for m in ctx.messages)


def test_resume_appends_to_resumed_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = SessionLog.create_new(Path("sessions"))
    old.append_user("hello from old", "t1")
    old.close()

    cur = SessionLog.create_new(Path("sessions"))
    ctx = Context(messages=[{"role": "system", "content": "x"}], session_log=cur)

    run(ctx, old.path.name)
    ctx.session_log.append_user("after resume", "t3")

    text = old.path.read_text()
    assert "hello from old" in text
    assert "after resume" in text


def test_resolve_bare_id(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path("sessions")
    assert _resolve("foo", root) == Path("sessions/foo.md")
    assert _resolve("foo.md", root) == Path("sessions/foo.md")
    assert _resolve("./elsewhere/foo.md", root) == Path("./elsewhere/foo.md")
    assert _resolve("/abs/foo.md", root) == Path("/abs/foo.md")
