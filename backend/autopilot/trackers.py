"""Issues from GitHub and Jira, in one shape.

An issue is addressed by a *ref*:
- GitHub: `owner/name#12`
- Jira:   `SHOP-12`. A Jira ticket is not tied to a repository: you choose one (or create one)
  when you work on it. A repository linked to the ticket's project is the default.
"""

import os
import re
import time
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from autopilot import atlassian, config, mcp_tools, store

GITHUB_REF = re.compile(r"([\w.-]+/[\w.-]+)#(\d+)")
JIRA_REF = re.compile(r"[A-Z][A-Z0-9_]+-\d+")


@dataclass
class Issue:
    ref: str
    source: str  # github or jira
    repo: str  # the GitHub repository the work goes to
    title: str
    body: str
    url: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _items(data: Any, key: str) -> list[dict[str, Any]]:
    """Tool results differ between server versions: a list, or a dict holding the list."""
    if isinstance(data, list):
        return [i for i in data if isinstance(i, dict)]
    if isinstance(data, dict):
        if isinstance(data.get("data"), dict):  # Atlassian wraps answers in {"data": ...}
            return _items(data["data"], key)
        for name in (key, "result", "items", "results", "nodes"):
            if isinstance(data.get(name), list):
                return [i for i in data[name] if isinstance(i, dict)]
    return []


def _get(item: dict[str, Any], *names: str) -> str:
    """First non-empty field, looking inside `fields` too (Jira)."""
    for source in (item, item.get("fields") or {}):
        for name in names:
            value = source.get(name)
            if isinstance(value, dict):
                value = value.get("name") or value.get("value")
            if value:
                return str(value)
    return ""


def _github_issue(repo: str, item: dict[str, Any]) -> Issue:
    number = int(item.get("number") or 0)
    return Issue(
        ref=f"{repo}#{number}",
        source="github",
        repo=repo,
        title=_get(item, "title"),
        body=_get(item, "body"),
        url=_get(item, "html_url", "url") or f"https://github.com/{repo}/issues/{number}",
    )


def _jira_issue(repo: str, item: dict[str, Any]) -> Issue:
    key = _get(item, "key")
    return Issue(
        ref=key,
        source="jira",
        repo=repo,
        title=_get(item, "summary", "title"),
        body=_get(item, "description"),
        url=atlassian.browse_url(key) or _get(item, "url"),
    )


def _search(jql: str) -> Any:
    return mcp_tools.jira(
        "searchJiraIssuesUsingJql", jql=jql, maxResults=50, fields=["summary", "description"]
    )


def _linked_repo(jira_key: str) -> str:
    project = jira_key.rsplit("-", 1)[0]
    return next((r["name"] for r in store.repos() if r["jira_project"] == project), "")


def jira_issues() -> list[Issue]:
    """Open Jira tickets across all projects (the `jira_jql` setting), whatever repository."""
    if not atlassian.connected():
        raise ValueError("Jira is not connected: click Connect Jira in Settings")
    jql = config.load()["jira_jql"] or config.DEFAULTS["jira_jql"]
    data = _search(jql)
    return [_jira_issue(_linked_repo(_get(item, "key")), item) for item in _items(data, "issues")]


def list_issues(repo: str, jira: bool = True) -> list[Issue]:
    """Open issues of a repository: its GitHub issues and (if `jira`) its linked Jira project's."""
    owner, name = repo.split("/", 1)
    data = mcp_tools.github("list_issues", owner=owner, repo=name, state="OPEN")
    issues = [
        _github_issue(repo, item)
        for item in _items(data, "issues")
        if "pull_request" not in item  # GitHub lists pull requests as issues too
    ]
    project = next((r["jira_project"] for r in store.repos() if r["name"] == repo), "")
    if jira and project and atlassian.connected():  # Jira not connected yet: GitHub issues only
        jql = f'project = "{project}" AND statusCategory != Done ORDER BY updated DESC'
        data = _search(jql)
        issues += [_jira_issue(repo, item) for item in _items(data, "issues")]
    return issues


def get_issue(ref: str) -> Issue:
    """The issue behind a ref. For Jira, `repo` is the linked repository, or empty if none."""
    ref = ref.strip()
    if match := GITHUB_REF.fullmatch(ref):
        repo, number = match[1], int(match[2])
        owner, name = repo.split("/", 1)
        data = mcp_tools.github("issue_read", owner=owner, repo=name, issue_number=number, method="get")
        if not isinstance(data, dict):
            raise mcp_tools.ToolError(f"unexpected answer for {ref}")
        return _github_issue(repo, data | {"number": number})
    if JIRA_REF.fullmatch(ref.upper()):
        key = ref.upper()
        data = mcp_tools.jira("getJiraIssue", issueIdOrKey=key, view="evidence")
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        if not isinstance(data, dict):
            raise mcp_tools.ToolError(f"unexpected answer for {key}")
        return _jira_issue(_linked_repo(key), data | {"key": key})
    raise ValueError(f"not an issue: {ref!r} (use owner/repo#12 or PROJ-12)")


def comment(issue: Issue, text: str) -> None:
    if issue.source == "github":
        owner, name = issue.repo.split("/", 1)
        number = int(issue.ref.rsplit("#", 1)[1])
        mcp_tools.github("add_issue_comment", owner=owner, repo=name, issue_number=number, body=text)
    else:
        mcp_tools.jira("addOrEditJiraIssueComment", issueIdOrKey=issue.ref, commentBody=text)


# Your repositories


def create_repo(name: str, private: bool = True, description: str = "") -> str:
    """Create a GitHub repository through MCP (with a README, so it has a branch to work from).
    `name` may be `org/name` to create it in an organization. Returns `owner/name`."""
    owner, _, short = name.rpartition("/")
    args: dict[str, Any] = {"name": short, "description": description, "private": private, "autoInit": True}
    if owner:
        args["organization"] = owner
    data = mcp_tools.github("create_repository", **args)
    full = _get(data, "full_name") if isinstance(data, dict) else ""
    url = _get(data, "html_url", "url") if isinstance(data, dict) else str(data)
    if not full and (match := re.search(r"github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)):
        full = match[1]
    if not full:
        login = _get(mcp_tools.github("get_me"), "login")
        full = f"{owner or login}/{short}"
    _cache.clear()  # the new repository should show in the list
    return full


GITHUB_API = os.environ.get("AUTOPILOT_GITHUB_API", "https://api.github.com")
_cache: dict[str, Any] = {}
CACHE_SECONDS = 300


def my_repos(refresh: bool = False) -> list[dict[str, Any]]:
    """Every repository the GitHub token can see: yours, your organizations', and shared ones.

    GitHub's MCP server has no tool for this (only search, which misses organization and
    collaborator repositories), so this one call uses GitHub's REST API directly.
    Kept for 5 minutes; `refresh` reads again.
    """
    token = config.load()["github_token"]
    if not token:
        raise mcp_tools.ToolError("GitHub is not connected: add a token in Settings")
    if not refresh and _cache.get("token") == token and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["repos"]
    repos: list[dict[str, Any]] = []
    for page in range(1, 11):  # at most 1000 repositories
        response = httpx.get(
            f"{GITHUB_API}/user/repos",
            params={
                "per_page": 100,
                "page": page,
                "sort": "pushed",
                "affiliation": "owner,collaborator,organization_member",
            },
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
            timeout=30,
        )
        if response.status_code == 401:
            raise mcp_tools.ToolError("GitHub rejected the token")
        if response.is_error:
            raise mcp_tools.ToolError(f"GitHub answered {response.status_code} when listing repositories")
        batch = response.json()
        repos += [
            {
                "name": r["full_name"],
                "private": bool(r.get("private")),
                "description": r.get("description") or "",
                "pushed_at": r.get("pushed_at") or "",
            }
            for r in batch
            if not r.get("archived")
        ]
        if len(batch) < 100:
            break
    _cache.update(token=token, at=time.time(), repos=repos)
    return repos
