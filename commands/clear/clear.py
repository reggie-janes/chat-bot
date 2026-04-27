"""`/clear` — drop the current conversation and start a fresh session file.

The previous session file is left on disk untouched; resume it later with
`/resume <filename>`.
"""

from typing import TYPE_CHECKING

from agent.session_log import SessionLog

if TYPE_CHECKING:
    from .. import Context


def run(ctx: "Context", args: str) -> None:
    del ctx.messages[1:]
    ctx.session_log.close()
    ctx.session_log = SessionLog.create_new(ctx.sessions_root)
    print(f"Session cleared. New session: {ctx.session_log.path.name}")
