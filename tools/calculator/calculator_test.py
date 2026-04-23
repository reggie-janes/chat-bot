import json

from .calculator import calculator


def test_basic_addition():
    result = json.loads(calculator("2 + 2"))
    assert result == {"result": 4}


def test_multiplication():
    result = json.loads(calculator("3 * 7"))
    assert result == {"result": 21}


def test_float_division():
    result = json.loads(calculator("10 / 3"))
    assert result["result"] == 10 / 3


def test_parentheses():
    result = json.loads(calculator("(2 + 3) * 4"))
    assert result == {"result": 20}


def test_invalid_characters():
    result = json.loads(calculator("import os"))
    assert "error" in result


def test_division_by_zero():
    result = json.loads(calculator("1 / 0"))
    assert "error" in result
