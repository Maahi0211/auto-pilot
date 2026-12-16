"""Talk to GitHub and Jira through their MCP servers, not hand-written REST calls.

- GitHub: GitHub's official remote MCP server, authenticated with your token.
- Jira:   Atlassian's official remote MCP server, signed in with OAuth (see `atlassian.py`).
"""

import asyncio
import json
import os
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

from autopilot import config

GITHUB_MCP_URL = os.environ.get("AUTOPILOT_GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/")


class ToolError(RuntimeError):
    pass


def _decode(result: Any) -> Any:
    """An MCP tool result as Python data: structured content, else JSON text, else text."""
    if getattr(result, "is_error", False):
        text = " ".join(getattr(c, "text", "") for c in result.content)
        raise ToolError(text or "the tool reported an error")
    if getattr(result, "structured_content", None):
        return result.structured_content
    texts = [c.text for c in result.content if getattr(c, "text", None) is not None]
    try:
        parsed = [json.loads(t) for t in texts]
    except ValueError:
        return "".join(texts)
    # One block holds the whole answer; several blocks are the items of a list.
    return parsed[0] if len(parsed) == 1 else parsed


decode = _decode


async def _call(session: ClientSession, tool: str, args: dict[str, Any]) -> Any:
    await session.initialize()
    return _decode(await session.call_tool(tool, args))


async def _github(tool: str, args: dict[str, Any]) -> Any:
    token = config.load()["github_token"]
    if not token:
        raise ToolError("GitHub is not connected: add a token in Settings")
    http = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
    async with http, streamable_http_client(GITHUB_MCP_URL, http_client=http) as (read, write):
        async with ClientSession(read, write) as session:
            return await _call(session, tool, args)


def github(tool: str, **args: Any) -> Any:
    return asyncio.run(_github(tool, args))


def jira(tool: str, **args: Any) -> Any:
    from autopilot import atlassian

    return atlassian.call(tool, **args)
