import json


def calculator(expression: str) -> str:
    """Evaluate a simple math expression."""
    allowed = set("0123456789+-*/.() ")
    if not all(c in allowed for c in expression):
        return json.dumps({"error": "Invalid characters in expression"})
    try:
        result = eval(expression)  # noqa: S307 — safe: only digits and operators allowed
        return json.dumps({"result": result})
    except Exception as e:
        return json.dumps({"error": str(e)})
