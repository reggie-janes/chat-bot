from fastmcp import FastMCP

from .calculator import mcp as calculator_mcp
from .math import mcp as math_mcp
from .notes import mcp as notes_mcp
from .time import mcp as time_mcp
from .weather import mcp as weather_mcp

mcp = FastMCP("todo-agent")
mcp.mount("calculator", calculator_mcp)
mcp.mount("math", math_mcp)
mcp.mount("notes", notes_mcp)
mcp.mount("time", time_mcp)
mcp.mount("weather", weather_mcp)
