from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .web_research import research

mcp = FastMCP("web_research")


@mcp.tool()
def web_research_tool(query: str, prompt: str, n: int = 3) -> str:
    """Search the web, fetch the top n results, and synthesise an answer to `prompt`. Multiple network calls plus an internal LLM call — slower than web_search/web_fetch but returns a much smaller payload."""
    return research(query, prompt, n)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "web_research",
        "description": (
            "Search the web for `query`, fetch the top `n` results, and "
            "synthesise a focused answer to `prompt` using their content. "
            "Use this when you want a grounded answer over multiple sources "
            "rather than reading raw pages yourself. Slower than web_search "
            "+ web_fetch (multiple network calls plus an internal summariser "
            "LLM call) but returns a much smaller payload — prefer it for "
            "multi-page research where you'd otherwise read the full text "
            "of several pages. Use web_search + web_fetch when you need raw "
            "page text or want to control exactly what gets read."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query, e.g. 'latest Python release notes'.",
                },
                "prompt": {
                    "type": "string",
                    "description": (
                        "Specific question or instruction the summariser "
                        "should answer using the fetched pages, e.g. 'List "
                        "the new features in Python 3.14 with one-line "
                        "descriptions.'"
                    ),
                },
                "n": {
                    "type": "integer",
                    "description": "Number of top search results to fetch and summarise. Default 3.",
                    "minimum": 1,
                    "maximum": 5,
                },
            },
            "required": ["query", "prompt"],
        },
    },
}


def dispatch(args: dict) -> str:
    return research(
        args.get("query", ""),
        args.get("prompt", ""),
        int(args.get("n", 3)),
    )
