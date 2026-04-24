# Math

MCP server that applies mathematical functions to a number.

## Tool

**Name:** `math` (OpenAI) / `math_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `function` | string (enum) | yes | One of `sqrt`, `exp`, `ln`. |
| `x` | number | yes | The input value. |

**Returns:** JSON string — either `{"result": <number>}` or `{"error": "<message>"}`.

## Supported functions

| Function | Description | Constraint |
|----------|-------------|------------|
| `sqrt` | Square root (√x) | `x >= 0` |
| `exp` | Exponential (eˣ) | may overflow for large `x` |
| `ln` | Natural logarithm (ln x) | `x > 0` |

## Examples

```
math("sqrt", 9)    -> {"result": 3.0}
math("exp", 1)     -> {"result": 2.718281828459045}
math("ln", 1)      -> {"result": 0.0}
math("sqrt", -1)   -> {"error": "sqrt requires x >= 0"}
math("ln", 0)      -> {"error": "ln requires x > 0"}
math("exp", 1000)  -> {"error": "math range error"}
```

## Files

- `math_funcs.py` — pure function `math_func(function: str, x: float) -> str`
- `mcp.py` — FastMCP `@mcp.tool()` wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `math_test.py` — pytest cases