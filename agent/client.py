"""Client and configuration: load env, build the OpenAI client, expose the system prompt and model list."""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

SYSTEM_PROMPT = (Path(__file__).parent / "system_prompt.md").read_text().strip()

MODELS_DIR = Path(__file__).parent.parent / "models"
CHAT_MODELS_FILE = MODELS_DIR / "chat.txt"
SUMMARIZE_MODELS_FILE = MODELS_DIR / "summarize.txt"


def load_models(path: Path) -> list[str]:
    """Read model IDs from `path`, one per line. Strip `#` comments and blanks."""
    if not path.exists():
        raise SystemExit(f"Error: {path.name} not found at {path}.")
    models: list[str] = []
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            models.append(line)
    if not models:
        raise SystemExit(f"Error: {path.name} contains no model IDs.")
    return models


CHAT_MODELS: list[str] = load_models(CHAT_MODELS_FILE)
SUMMARIZE_MODELS: list[str] = load_models(SUMMARIZE_MODELS_FILE)


def create_client() -> OpenAI:
    load_dotenv()
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise SystemExit("Error: Set OPENROUTER_API_KEY in your .env file.")
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)