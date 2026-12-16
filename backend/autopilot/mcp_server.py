"""Auto-Pilot as an MCP server, so you can drive it from Claude Code.

    claude mcp add autopilot -- autopilot mcp

Long jobs start in the background and return a run id; check them with `get_run`.
"""

from typing import Any

from mcp.server.mcpserver import MCPServer

from autopilot import jobs, store, trackers

server = MCPServer("autopilot")


@server.tool()
def list_repos() -> list[dict[str, Any]]:
    """Repositories Auto-Pilot works on."""
    return store.repos()


@server.tool()
def list_issues(repo: str) -> list[dict[str, Any]]:
    """Open GitHub and Jira issues of a repository (owner/name)."""
    return [i.to_dict() for i in trackers.list_issues(repo)]


@server.tool()
def work_on_issue(ref: str, repo: str = "") -> dict[str, Any]:
    """Start working on an issue (owner/name#12 or PROJ-12); opens a pull request when done.
    For a Jira ticket, `repo` (owner/name) chooses the repository; default: the linked one."""
    return {"run": jobs.start("issue", repo, ref)}


@server.tool()
def list_jira_tickets() -> list[dict[str, Any]]:
    """Open Jira tickets across projects. `repo` is the linked repository, or empty."""
    return [i.to_dict() for i in trackers.jira_issues()]


@server.tool()
def give_task(repo: str, text: str) -> dict[str, Any]:
    """Start a free-text coding task on a repository; opens a pull request when done."""
    return {"run": jobs.start("task", repo, text)}


@server.tool()
def ask_about_repo(repo: str, question: str) -> dict[str, Any]:
    """Ask a question about a repository's code. Read-only; the answer is in the run's `result`."""
    return {"run": jobs.start("question", repo, question)}


@server.tool()
def review_pull_request(repo: str, number: int) -> dict[str, Any]:
    """Start a review of a pull request; comments on it if there are problems."""
    return {"run": jobs.start("review", repo, str(number))}


@server.tool()
def get_run(run_id: int) -> dict[str, Any]:
    """Status, log and pull request link of a run."""
    return store.get_run(run_id) or {"error": "no such run"}


@server.tool()
def recent_runs() -> list[dict[str, Any]]:
    """The 20 most recent runs, without logs."""
    return [{k: v for k, v in r.items() if k != "log"} for r in store.runs(20)]
