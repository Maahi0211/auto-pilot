"""Publishing against a real git remote and the stand-in GitHub."""

import base64
import threading
from collections.abc import Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from autopilot_engine.publisher import PublishError, PublishRequest, git_auth_env, publish
from autopilot_engine.workspace import Workspace, WorkspaceError, WorkspaceManager
from stand_ins import GITHUB_TOKEN, REPOSITORY, Services, git, make_remote


@pytest.fixture
def services() -> Iterator[Services]:
    fake = Services()
    yield fake
    fake.close()


def prepared(tmp_path: Path, content: str) -> tuple[Workspace, str, Path]:
    remote = make_remote(tmp_path / "remotes")
    workspace = WorkspaceManager(tmp_path / "runs").create("r1", f"file://{remote}", "main")
    (workspace.path / "app.py").write_text(content)
    return workspace, workspace.snapshot().tree, remote


def request(remote: Path, services: Services) -> PublishRequest:
    return PublishRequest(
        remote_url=f"file://{remote}",
        api_url=f"{services.url}/gh",
        repository=REPOSITORY,
        branch="autopilot/shop-1-1",
        base_branch="main",
        title="SHOP-1: change",
        body="body",
    )


def test_publishing_twice_makes_one_branch_and_one_pull_request(
    tmp_path: Path, services: Services
) -> None:
    workspace, tree, remote = prepared(tmp_path, "new\n")
    first = publish(workspace, tree, request(remote, services), GITHUB_TOKEN)
    head = git(remote, "rev-parse", "autopilot/shop-1-1")
    second = publish(workspace, tree, request(remote, services), GITHUB_TOKEN)
    assert first == second and len(services.pulls) == 1
    assert git(remote, "rev-parse", "autopilot/shop-1-1") == head


def test_an_existing_branch_is_never_overwritten(tmp_path: Path, services: Services) -> None:
    workspace, tree, remote = prepared(tmp_path, "new\n")
    git(remote, "branch", "autopilot/shop-1-1", "main")
    before = git(remote, "rev-parse", "autopilot/shop-1-1")
    with pytest.raises(PublishError, match="already exists"):
        publish(workspace, tree, request(remote, services), GITHUB_TOKEN)
    assert git(remote, "rev-parse", "autopilot/shop-1-1") == before and not services.pulls


def test_refuses_other_branches_and_secrets(tmp_path: Path, services: Services) -> None:
    workspace, tree, remote = prepared(tmp_path, f"KEY = 'AKIA{'A' * 16}'\n")
    with pytest.raises(PublishError, match="AWS"):
        publish(workspace, tree, request(remote, services), GITHUB_TOKEN)
    with pytest.raises(PublishError, match="outside autopilot"):
        publish(workspace, tree, replace(request(remote, services), branch="main"), "t")
    assert not services.pulls


def test_the_token_reaches_git_through_the_environment_for_that_host_only() -> None:
    env = git_auth_env("https://github.com/o/r.git", "sekrit")
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
    assert "sekrit" not in str(env)  # encoded, and never part of a command line
    assert git_auth_env("file:///tmp/r.git", "sekrit") == {}


def test_git_really_sends_the_token_over_http(tmp_path: Path) -> None:
    received: list[str | None] = []

    class Recorder(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            received.append(self.headers.get("Authorization"))
            self.send_response(404)
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/o/r.git"
    try:
        with pytest.raises(WorkspaceError):
            WorkspaceManager(tmp_path).create("r1", url, "main", git_auth_env(url, "sekrit"))
    finally:
        server.shutdown()
        server.server_close()
    expected = base64.b64encode(b"x-access-token:sekrit").decode()
    assert received and received[0] == f"Basic {expected}"
