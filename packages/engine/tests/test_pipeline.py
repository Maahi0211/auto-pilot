"""The execution pieces joined: workspace, agent, snapshot, sandboxed validation."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from autopilot_contracts.agents import AgentMode, AgentRequest
from autopilot_engine.docker import find_docker, image_present
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.claude import ClaudeCodeProvider
from autopilot_engine.sandbox import run_commands
from autopilot_engine.workspace import Change, WorkspaceManager

IMAGE = "python:3.13-slim"
CHECK = "python -c 'from calc import add; assert add(2, 3) == 5'"

pytestmark = pytest.mark.skipif(
    find_docker() is None or not image_present(IMAGE),
    reason=f"needs a running Docker with {IMAGE}",
)


def scripted(workspace: Path) -> None:
    (workspace / "calc.py").write_text("def add(a, b):\n    return a + b\n")


def real_claude(workspace: Path) -> None:
    request = AgentRequest(
        mode=AgentMode.IMPLEMENT,
        prompt="The function add in calc.py is wrong. Fix it. Change nothing else.",
        workspace=workspace,
        timeout_seconds=180,
    )
    result = ClaudeCodeProvider(model="haiku").run(request, lambda _: None, CancelToken())
    assert result.ok, f"{result.error_category}: {result.detail}"


LIVE = pytest.param(
    real_claude,
    marks=[
        pytest.mark.live,
        pytest.mark.skipif(
            os.environ.get("AUTOPILOT_LIVE_TESTS") != "1",
            reason="uses subscription quota; set AUTOPILOT_LIVE_TESTS=1",
        ),
    ],
    id="claude",
)


@pytest.mark.parametrize("edit", [pytest.param(scripted, id="scripted"), LIVE])
def test_a_bug_is_fixed_and_proven_fixed(edit: Callable[[Path], None], tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    origin.mkdir()
    (origin / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", *identity, *args], cwd=origin, check=True)
    workspace = WorkspaceManager(tmp_path / "runs").create("demo", str(origin), "main")

    def validate(tree: str, name: str) -> bool:
        workspace.materialize(tree, tmp_path / name)
        return run_commands(IMAGE, tmp_path / name, [CHECK], timeout_seconds=60)[0].passed

    assert not validate(workspace.snapshot().tree, "before"), "the baseline must fail"
    edit(workspace.path)
    snapshot = workspace.snapshot()

    assert snapshot.changes == (Change("M", "calc.py"),)
    assert validate(snapshot.tree, "after")
    assert "a - b" in (origin / "calc.py").read_text(), "the original is untouched"
