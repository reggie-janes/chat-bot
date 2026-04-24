import json
import math

from .math_funcs import math_func


def test_sqrt():
    result = json.loads(math_func("sqrt", 9))
    assert result == {"result": 3.0}


def test_sqrt_zero():
    result = json.loads(math_func("sqrt", 0))
    assert result == {"result": 0.0}


def test_sqrt_negative():
    result = json.loads(math_func("sqrt", -1))
    assert "error" in result


def test_exp():
    result = json.loads(math_func("exp", 1))
    assert abs(result["result"] - math.e) < 1e-10


def test_exp_zero():
    result = json.loads(math_func("exp", 0))
    assert result == {"result": 1.0}


def test_exp_overflow():
    result = json.loads(math_func("exp", 1000))
    assert "error" in result


def test_ln():
    result = json.loads(math_func("ln", math.e))
    assert abs(result["result"] - 1.0) < 1e-10


def test_ln_one():
    result = json.loads(math_func("ln", 1))
    assert result == {"result": 0.0}


def test_ln_non_positive():
    result = json.loads(math_func("ln", 0))
    assert "error" in result
    result = json.loads(math_func("ln", -5))
    assert "error" in result


def test_unknown_function():
    result = json.loads(math_func("cos", 1))
    assert "error" in result
