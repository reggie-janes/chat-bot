from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .web_search import search

mcp = FastMCP("web_search")


@mcp.tool()
def web_search_tool(query: str, max_results: int = 5) -> str:
    """Search the web for information. Returns a list of results with titles, URLs, and snippets. Network call — may be slow or fail."""
    return search(query, max_results)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for a query. Returns a list of {title, url, snippet} results. Use this when you don't know the URL you need; pair with web_fetch to read a specific page in full.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query, e.g. 'latest Python release notes'.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return. Default 5.",
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["query"],
        },
    },
}


def dispatch(args: dict) -> str:
    return search(args.get("query", ""), int(args.get("max_results", 5)))
