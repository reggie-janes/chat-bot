# Package is named `tools/` (not `mcp/`) to avoid shadowing the `mcp` PyPI
# package, which is a transitive dependency of fastmcp.
from openai.types.chat import ChatCompletionFunctionToolParam

from .calculator import OPENAI_SCHEMA as _calc_schema, dispatch as _calc_dispatch
from .math import OPENAI_SCHEMA as _math_schema, dispatch as _math_dispatch
from .notes import OPENAI_SCHEMA as _notes_schema, dispatch as _notes_dispatch
from .time import OPENAI_SCHEMA as _time_schema, dispatch as _time_dispatch
from .weather import OPENAI_SCHEMA as _weather_schema, dispatch as _weather_dispatch
from .web_fetch import OPENAI_SCHEMA as _web_fetch_schema, dispatch as _web_fetch_dispatch
from .web_research import OPENAI_SCHEMA as _web_research_schema, dispatch as _web_research_dispatch
from .web_search import OPENAI_SCHEMA as _web_search_schema, dispatch as _web_search_dispatch

TOOL_SCHEMAS: list[ChatCompletionFunctionToolParam] = [
    _calc_schema,
    _math_schema,
    _notes_schema,
    _time_schema,
    _weather_schema,
    _web_fetch_schema,
    _web_research_schema,
    _web_search_schema,
]

# Keys MUST match the `function.name` field in each OPENAI_SCHEMA above —
# `execute_tool_call` looks up the dispatcher by the name the model emitted.
TOOL_FUNCTIONS = {
    "calculator": _calc_dispatch,
    "math": _math_dispatch,
    "manage_notes": _notes_dispatch,
    "get_current_time": _time_dispatch,
    "get_weather": _weather_dispatch,
    "web_fetch": _web_fetch_dispatch,
    "web_research": _web_research_dispatch,
    "web_search": _web_search_dispatch,
}
