"""Push a validated tree and open a draft pull request (ADR-0008, ADR-0010).

Trusted code: it never runs anything from the repository. The token reaches git
through its environment, never its arguments, and is never written to disk.

Every step checks what already exists, so publishing again after a crash does not
create a second branch or pull request.
"""

import base64
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from autopilot_engine.policies import Verdict, evaluate
from autopilot_engine.workspace import Workspace, WorkspaceError

_AUTHOR = "Auto-Pilot"
_EMAIL = "auto-pilot@users.noreply.invalid"


class PublishError(RuntimeError):
    pass


@dataclass(frozen=True)
class PublishRequest:
    remote_url: str
    api_url: str
    repository: str  # owner/name
    branch: str
    base_branch: str
    title: str
    body: str
    draft: bool = True


@dataclass(frozen=True)
class PullRequestRef:
    number: int
    url: str


def git_auth_env(remote_url: str, token: str) -> dict[str, str]:
    """Environment that makes git send the token to this host only."""
    parts = urlsplit(remote_url)
    if parts.scheme not in ("http", "https") or not token:
        return {}
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"http.{parts.scheme}://{parts.netloc}/.extraHeader",
        "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}",
    }


def _commit(workspace: Workspace, tree: str, title: str) -> str:
    # The date is stored so that a repeated publish produces the same commit.
    record = workspace.run_dir / "publish.json"
    try:
        date = json.loads(record.read_text())["date"]
    except (OSError, ValueError, KeyError):
        date = f"{int(time.time())} +0000"
        record.write_text(json.dumps({"date": date}))
    identity: dict[str, str] = {}
    for role in ("AUTHOR", "COMMITTER"):
        identity |= {
            f"GIT_{role}_NAME": _AUTHOR,
            f"GIT_{role}_EMAIL": _EMAIL,
            f"GIT_{role}_DATE": date,
        }
    return workspace.commit(tree, title, identity)


def _pull_request(request: PublishRequest, token: str) -> PullRequestRef:
    owner = request.repository.split("/")[0]
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "auto-pilot",
    }
    path = f"/repos/{request.repository}/pulls"
    try:
        with httpx.Client(base_url=request.api_url, headers=headers, timeout=30) as client:
            found = client.get(
                path,
                params={
                    "head": f"{owner}:{request.branch}",
                    "base": request.base_branch,
                    "state": "all",
                },
            )
            found.raise_for_status()
            if existing := found.json():
                return PullRequestRef(existing[0]["number"], existing[0]["html_url"])
            created = client.post(
                path,
                json={
                    "title": request.title,
                    "body": request.body,
                    "head": request.branch,
                    "base": request.base_branch,
                    "draft": request.draft,
                },
            )
            if created.status_code == 422 and "draft" in created.text.lower():
                raise PublishError(
                    "this repository does not allow draft pull requests; the branch was "
                    f"pushed as {request.branch}"
                )
            created.raise_for_status()
            data = created.json()
    except httpx.HTTPStatusError as exc:
        raise PublishError(
            f"GitHub answered {exc.response.status_code}: {exc.response.text[:300]}"
        ) from exc
    except httpx.HTTPError as exc:
        raise PublishError(f"GitHub could not be reached: {exc}") from exc
    return PullRequestRef(data["number"], data["html_url"])


def publish(
    workspace: Workspace,
    tree: str,
    request: PublishRequest,
    token: str,
    protected_paths: Sequence[str] = (),
) -> PullRequestRef:
    if not request.branch.startswith("autopilot/"):
        raise PublishError(f"refusing to push outside autopilot/: {request.branch}")
    try:
        workspace.reset(tree)
        snapshot = workspace.snapshot()
        if not snapshot.changes:
            raise PublishError("there is nothing to publish")
        verdict = evaluate(snapshot, protected_paths)
        if verdict.verdict is Verdict.FORBIDDEN:
            raise PublishError("; ".join(verdict.reasons))

        env = git_auth_env(request.remote_url, token)
        commit = _commit(workspace, tree, request.title)
        existing = workspace.remote_branch(request.remote_url, request.branch, env)
        if existing is None:
            workspace.push(request.remote_url, commit, request.branch, env)
        elif existing != commit:
            raise PublishError(f"branch {request.branch} already exists with other content")
    except WorkspaceError as exc:
        raise PublishError(str(exc)) from exc
    return _pull_request(request, token)
