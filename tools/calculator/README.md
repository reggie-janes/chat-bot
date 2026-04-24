# Calculator

MCP server that evaluates simple arithmetic expressions.

## Tool

**Name:** `calculator` (OpenAI) / `calculator_tool` (MCP)

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `expression` | string | yes | Math expression using digits, `+ - * /`, parentheses, and spaces. |

**Returns:** JSON string — either `{"result": <number>}` or `{"error": "<message>"}`.

## Examples

```
calculator("2 + 2")                 -> {"result": 4}
calculator("3.14 * 10**2")          -> {"error": "Invalid characters in expression"}
calculator("(1 + 2) * 3")           -> {"result": 9}
```

## Safety

The input is filtered to the character set `0123456789+-*/.() ` before being passed to `eval`. Characters outside this set (including `**`, letters, or underscores) are rejected with an error. This is a deliberately narrow allowlist — it is enough for the educational scope of the project, not a general-purpose math parser.

## Files

- `calculator.py` — pure function `calculator(expression: str) -> str`
- `mcp.py` — FastMCP `@mcp.tool()` wrapper, `OPENAI_SCHEMA`, and `dispatch()`
- `calculator_test.py` — pytest cases
