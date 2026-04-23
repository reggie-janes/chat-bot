from fastmcp import FastMCP

from .calculator import mcp as calculator_mcp
from .time import mcp as time_mcp
from .todo import mcp as todo_mcp

mcp = FastMCP("todo-agent")
mcp.mount("calculator", calculator_mcp)
mcp.mount("time", time_mcp)
mcp.mount("todo", todo_mcp)
