"""Stand-ins for Jira, GitHub and the coding agent, used by the end-to-end tests.

The HTTP server imitates only what Auto-Pilot calls. Passing against it does not
prove the real services behave the same way.
"""

import json
import subprocess
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from autopilot_contracts.agents import (
    AgentEvent,
    AgentMode,
    AgentRequest,
    AgentResult,
    AuthState,
    ProviderStatus,
)
from autopilot_contracts.config import RepositoryConfig
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import EventSink
from autopilot_engine.validation import CommandReport, Report
from autopilot_engine.workspace import Workspace

REPOSITORY = "octo/shop"
JIRA_TOKEN = "jira-secret-token"
GITHUB_TOKEN = "github-secret-token"

CONFIG = """version: 1
project: {name: shop, repository: octo/shop}
execution: {max_retries: 1}
validation: {image: unused, commands: [check]}
"""


def _doc(text: str) -> dict[str, Any]:
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


class Services:
    """State behind the stand-in Jira and GitHub."""

    def __init__(self) -> None:
        self.issues = {
            f"SHOP-{n}": {"summary": summary, "status": "To Do"}
            for n, summary in enumerate(
                ["Greet customers by name", "Show prices with two decimals"], start=1
            )
        }
        self.comments: dict[str, list[dict[str, Any]]] = {}
        self.pulls: list[dict[str, Any]] = []
        handler = type("Handler", (_Handler,), {"services": self})
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def issue(self, key: str) -> dict[str, Any]:
        issue = self.issues[key]
        return {
            "key": key,
            "fields": {
                "summary": issue["summary"],
                "description": _doc(f"Please do this: {issue['summary']}."),
                "status": {"name": issue["status"]},
                "priority": {"name": "Medium"},
                "assignee": {"displayName": "Sam"},
                "project": {"key": key.split("-")[0]},
            },
        }


class _Handler(BaseHTTPRequestHandler):
    services: Services

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _reply(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> Any:
        return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

    def _authorized(self, path: str) -> bool:
        header = self.headers.get("Authorization", "")
        if path.startswith("/gh/"):
            return header == f"Bearer {GITHUB_TOKEN}"
        return header.startswith("Basic ")

    def do_GET(self) -> None:
        self._route("GET")

    def do_POST(self) -> None:
        self._route("POST")

    def _route(self, method: str) -> None:
        url = urlsplit(self.path)
        path, query = url.path, parse_qs(url.query)
        if not self._authorized(path):
            return self._reply({"message": "bad credentials"}, 401)
        s = self.services
        parts = path.strip("/").split("/")

        if path == "/rest/api/3/myself":
            return self._reply({"displayName": "Sam Owner"})
        if path == "/rest/api/3/search/jql":
            open_issues = [s.issue(k) for k, v in s.issues.items() if v["status"] != "Done"]
            return self._reply({"issues": open_issues})
        if path.startswith("/rest/api/3/issue/"):
            key = parts[4]
            if key not in s.issues:
                return self._reply({"errorMessages": ["not found"]}, 404)
            if parts[5:] == ["comment"]:
                comments = s.comments.setdefault(key, [])
                if method == "POST":
                    comments.append(self._body())
                    return self._reply({}, 201)
                return self._reply({"comments": comments})
            if parts[5:] == ["transitions"]:
                if method == "POST":
                    self._body()
                    s.issues[key]["status"] = "In Review"
                    return self._reply({})
                target = {"name": "In Review", "statusCategory": {"key": "indeterminate"}}
                return self._reply({"transitions": [{"id": "31", "to": target}]})
            return self._reply(s.issue(key))

        if path == "/gh/user":
            return self._reply({"login": "sam"})
        if path == "/gh/user/repos":
            return self._reply([{"full_name": REPOSITORY}])
        if path == f"/gh/repos/{REPOSITORY}":
            return self._reply({"full_name": REPOSITORY, "default_branch": "main"})
        if path == f"/gh/repos/{REPOSITORY}/contents/autopilot.yaml":
            return self._reply({"name": "autopilot.yaml"})
        if path == f"/gh/repos/{REPOSITORY}/pulls":
            if method == "POST":
                body = self._body()
                number = len(s.pulls) + 1
                pull = body | {
                    "number": number,
                    "state": "open",
                    "merged": False,
                    "html_url": f"https://github.example/{REPOSITORY}/pull/{number}",
                }
                s.pulls.append(pull)
                return self._reply(pull, 201)
            head = query.get("head", [":"])[0].split(":", 1)[1]
            return self._reply([p for p in s.pulls if p["head"] == head])
        if path.startswith(f"/gh/repos/{REPOSITORY}/pulls/"):
            return self._reply(s.pulls[int(parts[-1]) - 1])
        return self._reply({"message": "not found"}, 404)


def git(cwd: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    return subprocess.run(
        ["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def make_remote(root: Path) -> Path:
    """A bare repository at `root/octo/shop.git` with one commit."""
    seed = root / "seed"
    seed.mkdir(parents=True)
    (seed / "app.py").write_text("def greet():\n    return 'hello'\n")
    (seed / "autopilot.yaml").write_text(CONFIG)
    git(seed, "init", "-q", "-b", "main")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "base")
    remote = root / f"{REPOSITORY}.git"
    remote.parent.mkdir(parents=True)
    git(root, "clone", "-q", "--bare", str(seed), str(remote))
    return remote


NEW_CODE = "def greet(name):\n    return f'hello {name}'\n"


class ScriptedAgent:
    name = "claude"

    def __init__(self, edit: Callable[[Path, CancelToken], None] | None = None) -> None:
        self.edit = edit or (lambda ws, _: (ws / "app.py").write_text(NEW_CODE) and None)
        self.calls: list[AgentMode] = []

    def probe(self) -> ProviderStatus:
        return ProviderStatus(name=self.name, installed=True, version="0", auth=AuthState.SIGNED_IN)

    def run(self, request: AgentRequest, on_event: EventSink, cancel: CancelToken) -> AgentResult:
        self.calls.append(request.mode)
        on_event(AgentEvent(type="text", payload={"text": f"working: {request.mode}"}))
        output, text = None, ""
        if request.mode is AgentMode.ANALYSE:
            output = {"eligible": True, "reason": "clear", "questions": []}
        elif request.mode is AgentMode.PLAN:
            count = self.calls.count(AgentMode.PLAN)
            text = f"## Plan {count}\n\n1. Give `greet` a name argument.\n2. Keep the tests green."
        elif request.mode is AgentMode.REVIEW:
            output = {"findings": []}
        else:
            self.edit(request.workspace, cancel)
        return AgentResult(duration_seconds=0, output=output, text=text)


class ScriptedValidator:
    """Passes unless the recorded app.py contains `broken`."""

    def __init__(self, workspace: Workspace, config: RepositoryConfig, cancel: CancelToken) -> None:
        self.workspace = workspace

    def prepare(self) -> None:
        pass

    def validate(self, tree: str) -> Report:
        destination = self.workspace.run_dir / f"check-{tree}"
        if not destination.exists():
            self.workspace.materialize(tree, destination)
        passed = "broken" not in (destination / "app.py").read_text()
        command = CommandReport("check", passed, 0 if passed else 1, "exited", False, "output")
        return Report(passed, (command,))
