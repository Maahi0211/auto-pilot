"""Test setup: a temporary data folder, a fake GitHub MCP server and a local git remote."""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from autopilot import config

HERE = Path(__file__).parent


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Every test gets its own empty data folder and no real credentials."""
    monkeypatch.setattr(config, "HOME", tmp_path / "home")
    for var in ("GITHUB_TOKEN", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    return tmp_path / "home"


def git(cwd: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    return subprocess.run(["git", *who, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def remote(tmp_path, monkeypatch) -> Path:
    """A bare repository at <tmp>/remotes/octo/shop.git, used as 'GitHub'."""
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "app.py").write_text("def greet():\n    return 'hi'\n")
    git(seed, "init", "-q", "-b", "main")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "base")
    bare = tmp_path / "remotes" / "octo" / "shop.git"
    bare.parent.mkdir(parents=True)
    git(tmp_path, "clone", "-q", "--bare", str(seed), str(bare))
    monkeypatch.setenv("AUTOPILOT_GIT_BASE", (tmp_path / "remotes").as_uri())
    return bare


@pytest.fixture
def github(tmp_path, monkeypatch):
    """The fake GitHub MCP server. Yields a function returning the calls made so far."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    calls = tmp_path / "calls.jsonl"
    calls.touch()
    process = subprocess.Popen(
        [sys.executable, str(HERE / "fake_github_mcp.py"), str(port), str(calls)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    monkeypatch.setattr("autopilot.mcp_tools.GITHUB_MCP_URL", f"http://127.0.0.1:{port}/mcp")
    config.save({"github_token": "test-token"})
    try:
        yield lambda: [json.loads(line) for line in calls.read_text().splitlines()]
    finally:
        process.terminate()
        process.wait(10)


class FakeBrain:
    """Edits app.py like a coding agent would; answers questions from a script."""

    def __init__(self, answers: list[str] | None = None):
        self.answers = answers or []
        self.tasks: list[str] = []

    def ask(self, prompt: str) -> str:
        return self.answers.pop(0)

    def code(self, workdir: Path, task: str, log) -> str:
        self.tasks.append(task)
        (workdir / "app.py").write_text("def greet(name):\n    return f'hi {name}'\n")
        log("edited app.py")
        return "greet() now takes a name."

    def explore(self, workdir: Path, question: str, log) -> str:
        self.tasks.append(question)
        return f"It has {', '.join(sorted(p.name for p in workdir.iterdir() if p.name != '.git'))}."


@pytest.fixture
def brain(monkeypatch):
    fake = FakeBrain()
    monkeypatch.setattr("autopilot.llm.brain", lambda: fake)
    return fake
