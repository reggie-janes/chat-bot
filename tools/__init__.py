from openai.types.chat import ChatCompletionFunctionToolParam

from .calculator_mcp import OPENAI_SCHEMA as _calc_schema, dispatch as _calc_dispatch
from .time_mcp import OPENAI_SCHEMA as _time_schema, dispatch as _time_dispatch
from .todo_mcp import OPENAI_SCHEMA as _todo_schema, dispatch as _todo_dispatch

TOOL_SCHEMAS: list[ChatCompletionFunctionToolParam] = [_calc_schema, _time_schema, _todo_schema]

TOOL_FUNCTIONS = {
    "calculator": _calc_dispatch,
    "get_current_time": _time_dispatch,
    "manage_todo": _todo_dispatch,
}
