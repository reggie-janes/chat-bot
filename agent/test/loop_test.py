import builtins

from .. import loop as loop_module


def _scripted_input(*lines):
    it = iter(lines)

    def fake_input(_prompt=""):
        try:
            return next(it)
        except StopIteration:
            raise EOFError
    return fake_input


def test_unexpected_exception_does_not_kill_repl(tmp_path, monkeypatch, capsys):
    snapshots: list[list[dict]] = []

    def first_call_boom(_client, messages):
        # Simulate run_agent partially mutating history before crashing.
        messages.append({"role": "assistant", "content": "partial", "tool_calls": []})
        raise ValueError("tool blew up")

    def second_call_snapshot(_client, messages):
        snapshots.append(list(messages))
        return "ok"

    behaviours = iter([first_call_boom, second_call_snapshot])
    monkeypatch.setattr(loop_module, "create_client", lambda: object())
    monkeypatch.setattr(loop_module, "run_agent", lambda c, m: next(behaviours)(c, m))
    monkeypatch.setattr(builtins, "input", _scripted_input("first", "second", "quit"))

    loop_module.main(sessions_root=tmp_path / "sessions")

    out = capsys.readouterr().out
    # The REPL printed the diagnostic but kept running.
    assert "ValueError: tool blew up" in out
    assert "Bye!" in out
    # By the time the second turn ran, the failed first turn (user message
    # AND the partial assistant message) had been rolled back.
    assert len(snapshots) == 1
    contents = [m.get("content") for m in snapshots[0]]
    assert "first" not in contents
    assert "partial" not in contents
    assert "second" in contents
