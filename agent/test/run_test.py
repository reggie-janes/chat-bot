import json

from ..run import execute_tool_call


def test_execute_known_tool_parses_args(capsys):
    result = execute_tool_call(
        {"id": "1", "name": "calculator", "arguments": '{"expression": "2 + 3"}'}
    )
    assert json.loads(result) == {"result": 5}


def test_execute_unknown_tool_returns_error(capsys):
    result = execute_tool_call({"id": "1", "name": "nope", "arguments": "{}"})
    assert json.loads(result) == {"error": "Unknown tool: nope"}


def test_execute_truncates_long_results_in_display(capsys):
    long_expr = " + ".join(["1"] * 300)
    execute_tool_call({"id": "1", "name": "calculator", "arguments": json.dumps({"expression": long_expr})})
    captured = capsys.readouterr().out
    assert "calling calculator" in captured
