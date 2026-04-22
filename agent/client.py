"""Client and configuration: load env, build the OpenAI client, expose the system prompt."""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

MODEL = "nvidia/nemotron-3-nano-30b-a3b:free"

SYSTEM_PROMPT = (Path(__file__).parent / "system_prompt.md").read_text().strip()


def create_client() -> OpenAI:
    load_dotenv()
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise SystemExit("Error: Set OPENROUTER_API_KEY in your .env file.")
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
