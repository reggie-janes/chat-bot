"""`/resume <filename>` — abandon the current session and continue an older one.

Writes future turns back to the same file, so the resumed session grows
over time rather than forking into a new file.
"""

from pathlib import Path
from typing import TYPE_CHECKING

from agent.session_log import SessionLog, parse_session_file

if TYPE_CHECKING:
    from .. import Context


def run(ctx: "Context", args: str) -> None:
    if not args:
        print("Usage: /resume <filename>")
        return

    target = _resolve(args, ctx.sessions_root)
    if not target.exists():
        print(f"No session file: {target}")
        return

    try:
        loaded = parse_session_file(target)
    except Exception as e:
        print(f"Failed to parse {target.name}: {type(e).__name__}: {e}")
        return

    del ctx.messages[1:]
    ctx.session_log.close()
    ctx.messages.extend(loaded)
    ctx.session_log = SessionLog.open_existing(target)
    print(f"Resumed {target.name} ({len(loaded)} messages loaded)")


def _resolve(arg: str, root: Path) -> Path:
    p = Path(arg)
    if p.is_absolute() or "/" in arg:
        return p
    if not arg.endswith(".md"):
        arg = arg + ".md"
    return root / arg
