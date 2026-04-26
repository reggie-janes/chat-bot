"""Interactive REPL loop: read user input, call the agent, handle errors, repeat."""

import traceback
from datetime import datetime
from typing import Any

import openai

from commands import COMMANDS
from tools.notes import render_prompt_section
from tools.time import refresh_session_time

from .client import SYSTEM_PROMPT, create_client
from .utils import format_api_error
from .run import run_agent


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def main() -> None:
    client = create_client()
    messages: list[Any] = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Trigger lazy eviction once at startup so any expiry notices print
    # before the first prompt rather than mixed into the first agent reply.
    render_prompt_section()

    print("Agent ready. Type 'quit' to exit.\n")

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
                cmd(messages, args.strip())
            continue

        # Seed/refresh the injected session timestamp once per user turn (not
        # per run_agent iteration, so tool loops don't churn the prompt).
        refresh_session_time()
        messages.append({"role": "user", "content": user_input, "_ts": _now()})
        # `turn_start` points one past the user message we just appended.
        # `turn_start - 1` is its index, so rolling back with
        # `del messages[turn_start - 1 :]` discards the user message AND any
        # partial assistant/tool messages `run_agent` added before failing —
        # leaving history in a clean, resendable state.
        turn_start = len(messages)
        try:
            reply = run_agent(client, messages)
        except openai.OpenAIError as e:
            del messages[turn_start - 1 :]
            print(f"[!] {format_api_error(e)}\n")
            continue
        except KeyboardInterrupt:
            del messages[turn_start - 1 :]
            print("\n[interrupted]\n")
            continue
        except Exception as e:
            # Catch-all so a tool bug or unexpected SDK error doesn't kill
            # the REPL with half-applied state. KeyboardInterrupt / SystemExit
            # are BaseException and still propagate.
            del messages[turn_start - 1 :]
            print(f"[!] {type(e).__name__}: {e}")
            traceback.print_exc()
            print()
            continue
        messages.append({"role": "assistant", "content": reply, "_ts": _now()})
        print()
