"""FastMCP server exposing Tavily web search and page extraction tools.

Run locally (stdio):   python server.py
Run over HTTP:         fastmcp run server.py --transport http --port 8000
Test in browser UI:    fastmcp dev inspector server.py
"""

import os
from pathlib import Path
from typing import Annotated, Any, Literal

from dotenv import load_dotenv
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field
from tavily import AsyncTavilyClient
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    TavilyKeylessLimitError,
    UsageLimitExceededError,
)

# Load TAVILY_API_KEY from the .env file next to this script, regardless of the
# working directory an MCP client (Claude Desktop, VS Code, etc.) launches from.
load_dotenv(Path(__file__).resolve().parent / ".env")

mcp = FastMCP(
    name="Tavily Search Server",
    instructions=(
        "Tools for retrieving live web data via Tavily. "
        "Use tavily_search for web queries and tavily_extract to read full page content from URLs."
    ),
)


def _get_tavily_client() -> AsyncTavilyClient:
    """Create an async Tavily client using TAVILY_API_KEY (or keyless fallback)."""
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    # Ignore placeholder values from .env templates so keyless fallback still works.
    if api_key.lower().startswith(("tvly-your", "your_api_key")):
        api_key = ""
    return AsyncTavilyClient(api_key=api_key or None)


def _to_tool_error(exc: Exception) -> ToolError:
    """Convert SDK exceptions into user-friendly MCP tool errors."""
    if isinstance(exc, InvalidAPIKeyError):
        return ToolError("Invalid Tavily API key. Check TAVILY_API_KEY in your .env file.")
    if isinstance(exc, TavilyKeylessLimitError):
        return ToolError(
            "Tavily's free keyless limit for this IP has been reached. "
            "Get a free API key at https://app.tavily.com and set TAVILY_API_KEY in .env."
        )
    if isinstance(exc, UsageLimitExceededError):
        return ToolError("Tavily credit/plan limit reached. Check your usage at https://app.tavily.com.")
    if isinstance(exc, ForbiddenError):
        return ToolError(f"Tavily access denied: {exc}")
    if isinstance(exc, BadRequestError):
        return ToolError(f"Invalid Tavily request: {exc}")
    return ToolError(f"Tavily request failed: {exc}")


@mcp.tool(
    title="Tavily Web Search",
    annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True},
)
async def tavily_search(
    query: Annotated[
        str,
        Field(description="The web search query to run on Tavily.", min_length=1),
    ],
    max_results: Annotated[
        int,
        Field(description="Maximum number of sources to return (1-20).", ge=1, le=20),
    ] = 5,
    search_depth: Annotated[
        Literal["basic", "advanced"],
        Field(description="'basic' is fast (1 credit); 'advanced' is more thorough (2 credits)."),
    ] = "basic",
    topic: Annotated[
        Literal["general", "news", "finance"],
        Field(description="Search category. Use 'news' for recent headlines and current events."),
    ] = "general",
    time_range: Annotated[
        Literal["day", "week", "month", "year"] | None,
        Field(description="Optional recency filter to only include pages published within this period."),
    ] = None,
    include_answer: Annotated[
        bool,
        Field(description="Include Tavily's LLM-generated summary answer at the top of the response."),
    ] = True,
) -> dict[str, Any]:
    """Search the web with Tavily and return a summary answer plus ranked source results.

    Each source includes its title, URL, relevant content snippet, and relevance score.
    """
    try:
        async with _get_tavily_client() as client:
            data = await client.search(
                query=query,
                max_results=max_results,
                search_depth=search_depth,
                topic=topic,
                time_range=time_range,
                include_answer=include_answer,
            )
    except Exception as exc:
        raise _to_tool_error(exc) from exc

    return {
        "query": query,
        "answer": data.get("answer"),
        "results": [
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "score": round(item.get("score") or 0.0, 4),
                **(
                    {"published_date": item["published_date"]}
                    if item.get("published_date")
                    else {}
                ),
            }
            for item in data.get("results", [])
        ],
        "response_time": data.get("response_time"),
    }


@mcp.tool(
    title="Tavily URL Extract",
    annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True},
)
async def tavily_extract(
    urls: Annotated[
        list[str],
        Field(description="List of web page URLs to fetch and extract clean content from."),
    ],
    extract_depth: Annotated[
        Literal["basic", "advanced"],
        Field(description="'basic' for standard pages; 'advanced' for complex or JavaScript-heavy pages."),
    ] = "basic",
) -> dict[str, Any]:
    """Extract clean markdown content from specific URLs using Tavily.

    Useful when a user shares links or you need the full page behind a search result.
    """
    if not urls:
        raise ToolError("Provide at least one URL to extract.")

    try:
        async with _get_tavily_client() as client:
            data = await client.extract(urls=urls, extract_depth=extract_depth)
    except Exception as exc:
        raise _to_tool_error(exc) from exc

    return {
        "results": [
            {
                "url": item.get("url", ""),
                "content": item.get("raw_content", ""),
            }
            for item in data.get("results", [])
        ],
        "failed_results": data.get("failed_results", []),
    }


if __name__ == "__main__":
    # Default transport is stdio (used by Claude Desktop, VS Code, MCP Inspector).
    # For HTTP instead, run: fastmcp run server.py --transport http --port 8000
    mcp.run()
