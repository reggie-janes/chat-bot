from fastmcp import FastMCP

from .calculator_mcp import mcp as calculator_mcp
from .time_mcp import mcp as time_mcp
from .todo_mcp import mcp as todo_mcp

mcp = FastMCP("todo-agent")
mcp.mount("calculator", calculator_mcp)
mcp.mount("time", time_mcp)
mcp.mount("todo", todo_mcp)
