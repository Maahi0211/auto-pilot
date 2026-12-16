"""Local git work: one clone per repository in the data folder.

The token is passed per command as an HTTP header, so it is never written to `.git/config`.
"""

import base64
import os
import subprocess
from pathlib import Path

from autopilot import config

IDENTITY = ["-c", "user.name=Auto-Pilot", "-c", "user.email=autopilot@users.noreply.github.com"]


def _auth() -> list[str]:
    token = config.load()["github_token"]
    if not token:
        return []
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return ["-c", f"http.extraHeader=Authorization: Basic {basic}"]


def git(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *_auth(), *IDENTITY, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if done.returncode:
        error = done.stderr.strip()
        if args[0] in ("push", "clone", "fetch") and ("403" in error or "Permission to" in error):
            raise RuntimeError(
                f"GitHub refused the {args[0]}: the token cannot write to this repository. Give the "
                "token access to it with Contents set to read and write, then try again."
                if args[0] == "push"
                else f"GitHub refused the {args[0]}: the token cannot read this repository."
            )
        raise RuntimeError(f"git {args[0]} failed: {error[-400:]}")
    return done.stdout.strip()


def remote_url(repo: str) -> str:
    base = os.environ.get("AUTOPILOT_GIT_BASE", "https://github.com")
    return f"{base}/{repo}.git"


def fresh_checkout(repo: str, branch: str = "") -> Path:
    """An up-to-date clean copy of the default branch, on a new branch `branch` (or detached)."""
    path = config.HOME / "workspaces" / repo.replace("/", "__")
    if not (path / ".git").exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        git(path.parent, "clone", "--quiet", remote_url(repo), path.name)
    git(path, "fetch", "--quiet", "origin")
    git(path, "remote", "set-head", "origin", "--auto")
    default = git(path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/", 1)[1]
    target = ["-B", branch] if branch else ["--detach"]
    git(path, "checkout", "--quiet", "--force", *target, f"origin/{default}")
    git(path, "clean", "-fdq")
    return path


def default_branch(path: Path) -> str:
    return git(path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").split("/", 1)[1]


def commit_and_push(path: Path, branch: str, message: str) -> bool:
    """Commit everything and push. False if there was nothing to commit."""
    git(path, "add", "-A")
    if not git(path, "status", "--porcelain"):
        return False
    git(path, "commit", "--quiet", "-m", message)
    git(path, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}")
    return True
