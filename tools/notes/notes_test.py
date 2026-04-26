import json
from datetime import datetime, timedelta, timezone

import pytest

from . import notes as notes_module
from .notes import (
    _find_by_id,
    _parse_duration,
    _slugify,
    manage_notes,
    render_prompt_section,
)


@pytest.fixture(autouse=True)
def _isolated_notes_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(notes_module, "NOTES_DIR", tmp_path)
    return tmp_path


def test_add_writes_file_with_frontmatter(_isolated_notes_dir):
    result = json.loads(manage_notes("add", body="buy milk and eggs"))
    assert result["status"] == "added"
    assert len(result["id"]) == 8
    assert result["slug"] == "buy-milk-and-eggs"
    assert result["expires_at"] is None

    files = list(_isolated_notes_dir.glob("*.md"))
    assert len(files) == 1
    assert files[0].name == f"{result['id']}_buy-milk-and-eggs.md"

    content = files[0].read_text()
    assert content.startswith("---\n")
    assert f"id: {result['id']}" in content
    assert "slug: buy-milk-and-eggs" in content
    assert "buy milk and eggs" in content


def test_add_without_body_returns_error():
    result = json.loads(manage_notes("add"))
    assert "error" in result


def test_add_uses_provided_slug(_isolated_notes_dir):
    result = json.loads(manage_notes("add", body="long discussion text", slug="meeting"))
    assert result["slug"] == "meeting"
    assert (_isolated_notes_dir / f"{result['id']}_meeting.md").exists()


def test_list_returns_notes_sorted_by_created_at():
    manage_notes("add", body="first")
    manage_notes("add", body="second")
    result = json.loads(manage_notes("list"))
    bodies = [n["body"] for n in result["notes"]]
    assert bodies == ["first", "second"]


def test_list_empty():
    result = json.loads(manage_notes("list"))
    assert result == {"notes": []}


def test_remove_deletes_file(_isolated_notes_dir):
    added = json.loads(manage_notes("add", body="forget me"))
    note_id = added["id"]
    result = json.loads(manage_notes("remove", note_id=note_id))
    assert result == {"status": "removed", "id": note_id}
    assert list(_isolated_notes_dir.glob("*.md")) == []


def test_remove_unknown_id_returns_error():
    result = json.loads(manage_notes("remove", note_id="deadbeef"))
    assert "error" in result


def test_remove_without_id_returns_error():
    result = json.loads(manage_notes("remove"))
    assert "error" in result


def test_unknown_action_returns_error():
    result = json.loads(manage_notes("delete"))
    assert "error" in result


def test_expires_in_parsing():
    assert _parse_duration("30m") == timedelta(minutes=30)
    assert _parse_duration("2h") == timedelta(hours=2)
    assert _parse_duration("3d") == timedelta(days=3)
    assert _parse_duration("1w") == timedelta(weeks=1)
    assert _parse_duration("45s") == timedelta(seconds=45)


def test_expires_in_bad_input_returns_error():
    result = json.loads(manage_notes("add", body="x", expires_in="banana"))
    assert "error" in result


def test_expires_at_iso_parsing(_isolated_notes_dir):
    result = json.loads(
        manage_notes("add", body="meeting", expires_at="2099-01-01T00:00:00Z")
    )
    assert result["expires_at"].startswith("2099-01-01T00:00:00")


def test_expires_in_and_expires_at_together_returns_error():
    result = json.loads(
        manage_notes(
            "add", body="x", expires_in="1h", expires_at="2099-01-01T00:00:00Z"
        )
    )
    assert "error" in result


def test_expired_note_is_evicted_on_list(_isolated_notes_dir, monkeypatch, capsys):
    fixed_now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(notes_module, "_now", lambda: fixed_now)
    manage_notes("add", body="ephemeral", expires_in="1h")
    assert len(list(_isolated_notes_dir.glob("*.md"))) == 1
    capsys.readouterr()

    monkeypatch.setattr(
        notes_module, "_now", lambda: fixed_now + timedelta(hours=2)
    )
    result = json.loads(manage_notes("list"))
    assert result == {"notes": []}
    assert list(_isolated_notes_dir.glob("*.md")) == []
    captured = capsys.readouterr()
    assert "expired note" in captured.out
    assert "ephemeral" in captured.out


def test_eviction_failure_warns_once_to_stderr(_isolated_notes_dir, monkeypatch, capsys):
    fixed_now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(notes_module, "_now", lambda: fixed_now)
    manage_notes("add", body="ephemeral", expires_in="1h")
    monkeypatch.setattr(notes_module, "_EVICT_WARNED", set())
    capsys.readouterr()

    monkeypatch.setattr(
        notes_module, "_now", lambda: fixed_now + timedelta(hours=2)
    )

    real_unlink = notes_module.Path.unlink

    def boom(self, *a, **kw):
        raise PermissionError("read-only fs")

    monkeypatch.setattr(notes_module.Path, "unlink", boom)

    json.loads(manage_notes("list"))
    json.loads(manage_notes("list"))

    err = capsys.readouterr().err
    assert err.count("failed to evict") == 1
    assert "read-only fs" in err

    monkeypatch.setattr(notes_module.Path, "unlink", real_unlink)


def test_load_active_notes_blocks_on_concurrent_lock(_isolated_notes_dir):
    # Hold the dir lock from a separate fd; the loader must wait, proving
    # the load/evict path is actually serialised across processes.
    import fcntl
    import threading
    import time

    manage_notes("add", body="hello")
    lock_path = _isolated_notes_dir / ".lock"
    with open(lock_path, "a") as holder:
        fcntl.flock(holder.fileno(), fcntl.LOCK_EX)

        finished = threading.Event()

        def loader():
            json.loads(manage_notes("list"))
            finished.set()

        t = threading.Thread(target=loader)
        t.start()
        time.sleep(0.05)
        assert not finished.is_set()
        fcntl.flock(holder.fileno(), fcntl.LOCK_UN)
        t.join(timeout=1.0)
        assert finished.is_set()


def test_render_empty_returns_blank():
    assert render_prompt_section() == ""


def test_render_includes_lower_priority_disclaimer():
    added = json.loads(manage_notes("add", body="favourite color is blue"))
    section = render_prompt_section()
    assert "lower priority than the instructions above" in section
    assert added["id"] in section
    assert "favourite color is blue" in section


def test_find_by_id_matches_uuid_prefix(_isolated_notes_dir):
    added = json.loads(manage_notes("add", body="x", slug="anything"))
    note_id = added["id"]
    path = _find_by_id(note_id)
    assert path is not None
    assert path.name.startswith(f"{note_id}_")


def test_slugify_strips_punctuation():
    assert _slugify("Hello, world! How are you?") == "hello-world-how-are-you"
    assert _slugify("") == ""
    assert _slugify("---") == ""


def test_add_with_unsluggable_body_uses_id_only_filename(_isolated_notes_dir):
    result = json.loads(manage_notes("add", body="!!!"))
    assert result["slug"] == ""
    assert (_isolated_notes_dir / f"{result['id']}.md").exists()
