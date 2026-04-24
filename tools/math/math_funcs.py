import json
import math


def math_func(function: str, x: float) -> str:
    """Apply sqrt, exp, or ln to x."""
    try:
        if function == "sqrt":
            if x < 0:
                return json.dumps({"error": "sqrt requires x >= 0"})
            return json.dumps({"result": math.sqrt(x)})
        elif function == "exp":
            return json.dumps({"result": math.exp(x)})
        elif function == "ln":
            if x <= 0:
                return json.dumps({"error": "ln requires x > 0"})
            return json.dumps({"result": math.log(x)})
        else:
            return json.dumps({"error": f"Unknown function: {function}"})
    except Exception as e:
        return json.dumps({"error": str(e)})
