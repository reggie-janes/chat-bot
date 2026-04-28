"""Interactive REPL loop: read user input, call the agent, handle errors, repeat."""

try:
    import readline  # noqa: F401  — importing upgrades input() with line editing & history
except ImportError:
    # Windows: stdlib readline is unavailable. `pyreadline3` provides the same hook
    # if installed; otherwise input() falls back to the basic line editor.
    try:
        import pyreadline3  # noqa: F401
    except ImportError:
        pass
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

import openai

from commands import COMMANDS, Context
from tools.notes import render_prompt_section
from tools.time import refresh_session_time

from .client import SYSTEM_PROMPT, create_client
from .run import run_agent
from .session_log import SessionLog
from .utils import format_api_error


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def main(sessions_root: Path | None = None) -> None:
    client = create_client()
    messages: list[Any] = [{"role": "system", "content": SYSTEM_PROMPT}]
    root = sessions_root or Path("sessions")
    ctx = Context(
        messages=messages,
        session_log=SessionLog.create_new(root),
        sessions_root=root,
    )

    # Trigger lazy eviction once at startup so any expiry notices print
    # before the first prompt rather than mixed into the first agent reply.
    render_prompt_section()

    print(f"Agent ready. Session: {ctx.session_log.path.name}. Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Bye!")
            break

        if user_input.startswith("/"):
            name, _, args = user_input[1:].partition(" ")
            cmd = COMMANDS.get(name)
            if cmd is None:
                available = ", ".join("/" + c for c in COMMANDS)
                print(f"Unknown command: /{name}. Available: {available}\n")
            else:
                cmd(ctx, args.strip())
            continue

        # Seed/refresh the injected session timestamp once per user turn (not
        # per run_agent iteration, so tool loops don't churn the prompt).
        refresh_session_time()
        # Capture the index BEFORE appending so rollback is `del messages[turn_start:]`
        # without off-by-one math — drops the user message AND anything run_agent
        # added before failing, leaving history in a clean, resendable state.
        turn_start = len(messages)
        messages.append({"role": "user", "content": user_input, "_ts": _now()})
        try:
            reply = run_agent(client, messages)
        except openai.OpenAIError as e:
            del messages[turn_start:]
            print(f"[!] {format_api_error(e)}\n")
            continue
        except KeyboardInterrupt:
            del messages[turn_start:]
            print("\n[interrupted]\n")
            continue
        except Exception as e:
            # Catch-all so a tool bug or unexpected SDK error doesn't kill
            # the REPL with half-applied state. KeyboardInterrupt / SystemExit
            # are BaseException and still propagate.
            del messages[turn_start:]
            print(f"[!] {type(e).__name__}: {e}")
            traceback.print_exc()
            print()
            continue
        messages.append({"role": "assistant", "content": reply, "_ts": _now()})
        _log_turn(ctx, messages, turn_start)
        print()


def _log_turn(ctx: Context, messages: list[Any], turn_start: int) -> None:
    """Write the just-completed turn (user + assistant + tool messages) to the session log.

    Uses ctx.session_log so /clear or /resume mid-loop redirects future writes
    correctly. Walks the new tail messages[turn_start:] and dispatches by role.
    """
    for new in messages[turn_start:]:
        role = new.get("role")
        ts = new.get("_ts") or _now()
        if role == "user":
            ctx.session_log.append_user(new.get("content", ""), ts)
        elif role == "assistant":
            ctx.session_log.append_assistant(
                new.get("content"), new.get("tool_calls"), ts
            )
        elif role == "tool":
            tool_name = _tool_name_for(messages, new["tool_call_id"])
            ctx.session_log.append_tool(
                new["tool_call_id"], tool_name, new.get("content", ""), ts
            )
        elif role == "system":
            ctx.session_log.append_system_note(new.get("content", ""), ts)


def _tool_name_for(messages: list[Any], call_id: str) -> str:
    """Walk back through assistant messages to find the tool name for `call_id`."""
    for m in messages:
        if m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                if tc.get("id") == call_id:
                    return tc.get("function", {}).get("name", "?")
    return "?"
