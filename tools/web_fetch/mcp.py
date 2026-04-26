from fastmcp import FastMCP
from openai.types.chat import ChatCompletionFunctionToolParam

from .web_fetch import fetch

mcp = FastMCP("web_fetch")

DESCRIPTION = "Fetch a single URL and return its main-body content as Markdown (nav, ads, and footers are stripped). HTML pages only — PDFs and other binary formats are not supported. Use this when you already know the URL you want to read. Network call may be slow or fail."


@mcp.tool(description=DESCRIPTION)
def web_fetch_tool(url: str) -> str:
    return fetch(url)


OPENAI_SCHEMA: ChatCompletionFunctionToolParam = {
    "type": "function",
    "function": {
        "name": "web_fetch",
        "description": DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Absolute URL starting with http:// or https://, e.g. 'https://en.wikipedia.org/wiki/Python_(programming_language)'.",
                }
            },
            "required": ["url"],
        },
    },
}


def dispatch(args: dict) -> str:
    return fetch(args.get("url", ""))
