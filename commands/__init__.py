"""REPL slash commands. Intercepted in `agent/loop.py` before user input is sent to the model."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from agent.session_log import SessionLog

from .clear import run as clear_run
from .context import run as context_run
from .resume import run as resume_run


@dataclass
class Context:
    """State a slash command may inspect or mutate. The session_log field is
    re-bound by `/clear` and `/resume`, so commands must read it through ctx
    rather than capturing a reference at import time."""

    messages: list[Any]
    session_log: SessionLog
    sessions_root: Path = field(default_factory=lambda: Path("sessions"))


COMMANDS: dict[str, Callable[[Context, str], None]] = {
    "clear": clear_run,
    "context": context_run,
    "resume": resume_run,
}
