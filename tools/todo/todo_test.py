import json

from .todo import _todos, manage_todo


def setup_function():
    """Clear the todo list before each test."""
    _todos.clear()


def test_add_item():
    result = json.loads(manage_todo("add", "buy milk"))
    assert result == {"status": "added", "item": "buy milk", "total": 1}


def test_list_empty():
    result = json.loads(manage_todo("list"))
    assert result == {"todos": []}


def test_list_with_items():
    manage_todo("add", "item 1")
    manage_todo("add", "item 2")
    result = json.loads(manage_todo("list"))
    assert result == {"todos": ["item 1", "item 2"]}


def test_remove_item():
    manage_todo("add", "buy milk")
    result = json.loads(manage_todo("remove", "buy milk"))
    assert result == {"status": "removed", "item": "buy milk", "total": 0}


def test_remove_nonexistent():
    result = json.loads(manage_todo("remove", "nope"))
    assert "error" in result


def test_add_without_item():
    result = json.loads(manage_todo("add"))
    assert "error" in result


def test_unknown_action():
    result = json.loads(manage_todo("delete"))
    assert "error" in result
