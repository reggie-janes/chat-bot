"""Human-readable formatting for OpenAI/OpenRouter SDK errors."""

import openai


def format_api_error(err: openai.OpenAIError) -> str:
    """Turn an OpenAI/OpenRouter SDK error into a human-readable one-liner."""
    if isinstance(err, openai.RateLimitError):
        body = getattr(err, "body", None)
        if isinstance(body, dict):
            meta = (body.get("error") or {}).get("metadata") or {}
            raw = meta.get("raw")
            provider = meta.get("provider_name")
            if raw:
                return f"Rate limited by {provider or 'provider'}: {raw}"
        return "Rate limited. Please wait a moment before retrying."
    if isinstance(err, openai.AuthenticationError):
        return "Authentication failed. Check OPENROUTER_API_KEY in your .env file."
    if isinstance(err, openai.APIConnectionError):
        return "Could not reach OpenRouter. Check your network connection."
    return f"API error: {getattr(err, 'message', None) or err}"
