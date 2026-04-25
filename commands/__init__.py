"""REPL slash commands. Intercepted in `agent/loop.py` before user input is sent to the model."""

from typing import Any, Callable

from . import session

COMMANDS: dict[str, Callable[[list[Any], str], None]] = {
    "session": session.run,
}
