from fastmcp import FastMCP

from .calculator import mcp as calculator_mcp
from .math import mcp as math_mcp
from .notes import mcp as notes_mcp
from .time import mcp as time_mcp
from .weather import mcp as weather_mcp
from .web_fetch import mcp as web_fetch_mcp
from .web_research import mcp as web_research_mcp
from .web_search import mcp as web_search_mcp

mcp = FastMCP("todo-agent")
mcp.mount("calculator", calculator_mcp)
mcp.mount("math", math_mcp)
mcp.mount("notes", notes_mcp)
mcp.mount("time", time_mcp)
mcp.mount("weather", weather_mcp)
mcp.mount("web_fetch", web_fetch_mcp)
mcp.mount("web_research", web_research_mcp)
mcp.mount("web_search", web_search_mcp)
