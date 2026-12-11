"""The parts of Jira Cloud REST v3 that Auto-Pilot uses (ADR-0010)."""

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx

ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9_]+-[1-9][0-9]*")
_FIELDS = "summary,description,status,priority,assignee,project"
_MAX_ISSUES = 500


class JiraError(RuntimeError):
    pass


@dataclass(frozen=True)
class Issue:
    key: str
    project: str
    title: str
    description: str
    status: str
    priority: str
    assignee: str


def check_site_url(url: str, allow_any: bool) -> str:
    """The token is sent to this address, so only Jira Cloud is accepted."""
    url = url.strip().rstrip("/")
    parts = urlsplit(url if "://" in url else f"https://{url}")
    if allow_any:
        return f"{parts.scheme}://{parts.netloc}"
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".atlassian.net"):
        raise JiraError("the Jira site must look like https://your-name.atlassian.net")
    return f"https://{parts.hostname}"


def adf_to_text(node: Any) -> str:
    """Flatten Atlassian Document Format to plain text."""
    if not isinstance(node, dict):
        return ""
    kind = node.get("type")
    if kind == "text":
        return str(node.get("text", ""))
    if kind == "hardBreak":
        return "\n"
    if kind in ("mention", "emoji", "status"):
        return str(node.get("attrs", {}).get("text", ""))
    if kind in ("inlineCard", "blockCard"):
        return str(node.get("attrs", {}).get("url", ""))
    inner = "".join(adf_to_text(child) for child in node.get("content", []))
    if kind == "listItem":
        return f"- {inner.strip()}\n"
    if kind in ("paragraph", "heading", "codeBlock", "blockquote", "tableRow", "rule"):
        return inner + "\n"
    return inner


def _paragraphs(text: str) -> dict[str, Any]:
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": line}]}
            for line in text.splitlines()
            if line
        ],
    }


def _issue(data: dict[str, Any]) -> Issue:
    fields = data.get("fields") or {}

    def name(field: str, key: str = "name") -> str:
        return str((fields.get(field) or {}).get(key, ""))

    return Issue(
        key=data["key"],
        project=name("project", "key"),
        title=str(fields.get("summary") or ""),
        description=adf_to_text(fields.get("description")).strip(),
        status=name("status"),
        priority=name("priority"),
        assignee=name("assignee", "displayName"),
    )


class Jira:
    def __init__(self, site_url: str, email: str, token: str) -> None:
        self.site_url = site_url
        self._auth = (email, token)

    def _call(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = httpx.request(
                method,
                f"{self.site_url}/rest/api/3{path}",
                auth=self._auth,
                timeout=30,
                headers={"Accept": "application/json"},
                **kwargs,
            )
        except httpx.HTTPError as exc:
            raise JiraError(f"Jira could not be reached: {exc}") from exc
        if response.status_code == 401:
            raise JiraError("Jira rejected the email or API token")
        if response.is_error:
            raise JiraError(f"Jira answered {response.status_code}: {response.text[:300]}")
        return response.json() if response.content else None

    def myself(self) -> str:
        return str(self._call("GET", "/myself").get("displayName", ""))

    def issue(self, key: str) -> Issue:
        if not ISSUE_KEY.fullmatch(key):
            raise JiraError(f"not a Jira issue key: {key}")
        return _issue(self._call("GET", f"/issue/{key}", params={"fields": _FIELDS}))

    def open_issues(self, projects: list[str]) -> list[Issue]:
        quoted = ", ".join(f'"{key}"' for key in projects if re.fullmatch(r"[A-Z][A-Z0-9_]+", key))
        if not quoted:
            return []
        params: dict[str, Any] = {
            "jql": f"project in ({quoted}) AND statusCategory != Done ORDER BY updated DESC",
            "fields": _FIELDS,
            "maxResults": 100,
        }
        found: list[Issue] = []
        while len(found) < _MAX_ISSUES:
            page = self._call("GET", "/search/jql", params=params)
            found += [_issue(item) for item in page.get("issues", [])]
            if not (token := page.get("nextPageToken")):
                break
            params["nextPageToken"] = token
        return found

    def comment_once(self, key: str, marker: str, text: str) -> None:
        """Post a comment unless one with `marker` is already there."""
        existing = self._call(
            "GET", f"/issue/{key}/comment", params={"orderBy": "-created", "maxResults": 100}
        )
        if any(marker in adf_to_text(c.get("body")) for c in existing.get("comments", [])):
            return
        self._call("POST", f"/issue/{key}/comment", json={"body": _paragraphs(f"{text}\n{marker}")})

    def move_to(self, key: str, status: str) -> None:
        """Move to `status`. Auto-Pilot never moves an issue into a Done category."""
        if self.issue(key).status.casefold() == status.casefold():
            return
        for transition in self._call("GET", f"/issue/{key}/transitions").get("transitions", []):
            target = transition.get("to") or {}
            if str(target.get("name", "")).casefold() != status.casefold():
                continue
            if (target.get("statusCategory") or {}).get("key") == "done":
                raise JiraError(f"'{status}' is a Done status, which Auto-Pilot does not use")
            self._call(
                "POST", f"/issue/{key}/transitions", json={"transition": {"id": transition["id"]}}
            )
            return
        raise JiraError(f"{key} has no transition to '{status}'")
