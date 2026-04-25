"""Interactive REPL loop: read user input, call the agent, handle errors, repeat."""

from typing import Any

import openai

from tools.notes import render_prompt_section

from .client import SYSTEM_PROMPT, create_client
from .errors import format_api_error
from .run import run_agent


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

        messages.append({"role": "user", "content": user_input})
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
        messages.append({"role": "assistant", "content": reply})
        print()
