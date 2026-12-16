"""A stand-in for GitHub's MCP server, with the tool names Auto-Pilot calls.

Run: python fake_github_mcp.py PORT CALLS_FILE. Every call is appended to CALLS_FILE as JSON.
Passing against it proves our MCP client works; it does not prove GitHub answers the same way.
"""

import json
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer

PORT, CALLS = int(sys.argv[1]), sys.argv[2]
server = MCPServer("fake-github")
ISSUES = {
    1: {
        "number": 1,
        "title": "Greet by name",
        "body": "greet() should take a name.",
        "html_url": "https://github.example/octo/shop/issues/1",
    },
    2: {
        "number": 2,
        "title": "Redesign everything",
        "body": "Make it better somehow.",
        "html_url": "https://github.example/octo/shop/issues/2",
    },
}


def record(tool: str, **args: Any) -> None:
    with open(CALLS, "a") as f:
        f.write(json.dumps({"tool": tool, **args}) + "\n")


@server.tool()
def list_issues(owner: str, repo: str, state: str = "OPEN") -> dict[str, Any]:
    record("list_issues", owner=owner, repo=repo)
    pr = {"number": 3, "title": "a pull request", "pull_request": {}}
    return {"issues": [*ISSUES.values(), pr], "totalCount": 3}


@server.tool()
def issue_read(owner: str, repo: str, issue_number: int, method: str) -> dict[str, Any]:
    record("issue_read", issue_number=issue_number, method=method)
    return ISSUES[issue_number]


@server.tool()
def add_issue_comment(owner: str, repo: str, issue_number: int, body: str) -> dict[str, Any]:
    record("add_issue_comment", issue_number=issue_number, body=body)
    return {"id": 1}


@server.tool()
def create_pull_request(
    owner: str, repo: str, title: str, head: str, base: str, body: str = ""
) -> dict[str, Any]:
    record("create_pull_request", title=title, head=head, base=base, body=body)
    return {"number": 7, "html_url": f"https://github.example/{owner}/{repo}/pull/7"}


@server.tool()
def pull_request_read(owner: str, repo: str, pullNumber: int, method: str) -> Any:  # noqa: N803
    record("pull_request_read", pullNumber=pullNumber, method=method)
    if method == "get_diff":
        return "diff --git a/app.py b/app.py\n+def greet(name): return 'hi ' + nam\n"
    return {"number": pullNumber, "title": "Add greet"}


@server.tool()
def list_pull_requests(owner: str, repo: str, state: str = "open") -> list[dict[str, Any]]:
    record("list_pull_requests")
    return [{"number": 7, "title": "x", "html_url": "u", "head": {"ref": "autopilot/1-x"}}]


@server.tool()
def merge_pull_request(
    owner: str,
    repo: str,
    pullNumber: int,  # noqa: N803
    merge_method: str = "merge",
) -> dict[str, Any]:
    record("merge_pull_request", pullNumber=pullNumber, merge_method=merge_method)
    return {"merged": True}


if __name__ == "__main__":
    server.run("streamable-http", host="127.0.0.1", port=PORT)
