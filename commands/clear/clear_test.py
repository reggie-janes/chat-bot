from pathlib import Path

from agent.session_log import SessionLog
from commands import Context
from commands.clear.clear import run


def test_clear_strips_messages_and_mints_new_log(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    log = SessionLog.create_new(Path("sessions"))
    ctx = Context(
        messages=[
            {"role": "system", "content": "x"},
            {"role": "user", "content": "first", "_ts": "t1"},
            {"role": "assistant", "content": "reply", "_ts": "t2"},
        ],
        session_log=log,
    )
    old_path = log.path

    run(ctx, "")

    assert ctx.messages == [{"role": "system", "content": "x"}]
    assert ctx.session_log.path != old_path
    assert ctx.session_log.path.parent.name == "sessions"
    out = capsys.readouterr().out
    assert "Session cleared" in out
    assert ctx.session_log.path.name in out


def test_clear_leaves_old_file_on_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    log = SessionLog.create_new(Path("sessions"))
    log.append_user("hi", "t1")
    ctx = Context(messages=[{"role": "system", "content": "x"}], session_log=log)
    old_path = log.path

    run(ctx, "")

    assert old_path.exists()
    assert "hi" in old_path.read_text()
