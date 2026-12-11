"""The graph with a scripted agent and validator: routing, approvals, limits, recovery."""

import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from autopilot_contracts.agents import (
    AgentMode,
    AgentRequest,
    AgentResult,
    AuthState,
    ErrorCategory,
    ProviderStatus,
)
from autopilot_contracts.config import RepositoryConfig
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import EventSink
from autopilot_engine.validation import CommandReport, Report
from autopilot_engine.workflow.runner import ImplementationRunner, Result
from autopilot_engine.workspace import Workspace

CONFIG = """version: 1
project: {name: p, repository: o/p}
execution: {max_retries: 2}
validation: {image: unused, commands: [check]}
"""

Edit = Callable[[Path], None]


def write(name: str, content: str) -> Edit:
    def edit(workspace: Path) -> None:
        (workspace / name).write_text(content)

    return edit


class ScriptedAgent:
    name = "claude"

    def __init__(self, *edits: Edit) -> None:
        self.edits = list(edits) or [write("app.py", "good\n")]
        self.calls: list[AgentMode] = []
        self.prompts: list[str] = []
        self.eligible = True
        self.reviews: list[list[dict[str, object]]] = []
        self.fail_once: dict[AgentMode, ErrorCategory | Exception] = {}

    def probe(self) -> ProviderStatus:
        return ProviderStatus(name=self.name, installed=True, auth=AuthState.SIGNED_IN)

    def run(self, request: AgentRequest, on_event: EventSink, cancel: CancelToken) -> AgentResult:
        self.calls.append(request.mode)
        self.prompts.append(request.prompt)
        failure = self.fail_once.pop(request.mode, None)
        if isinstance(failure, Exception):
            (request.workspace / "half-written").write_text("partial")
            raise failure
        if failure:
            return AgentResult(duration_seconds=0, error_category=failure)
        output, text = None, ""
        if request.mode is AgentMode.ANALYSE:
            output = {"eligible": self.eligible, "reason": "r", "questions": ["which?"]}
        elif request.mode is AgentMode.PLAN:
            text = f"plan {self.calls.count(AgentMode.PLAN)}"
        elif request.mode is AgentMode.REVIEW:
            output = {"findings": self.reviews.pop(0) if self.reviews else []}
        else:
            (self.edits.pop(0) if len(self.edits) > 1 else self.edits[0])(request.workspace)
        return AgentResult(duration_seconds=0, output=output, text=text)


class TreeValidator:
    """Passes unless the recorded app.py says `bad`."""

    def __init__(self, workspace: Workspace, config: RepositoryConfig, cancel: CancelToken) -> None:
        self.workspace = workspace

    def prepare(self) -> None:
        pass

    def validate(self, tree: str) -> Report:
        destination = self.workspace.run_dir / f"check-{tree}"
        if not destination.exists():
            self.workspace.materialize(tree, destination)
        passed = (destination / "app.py").read_text() != "bad\n"
        command = CommandReport("check", passed, 0 if passed else 1, "exited", False, "output")
        return Report(passed, (command,))


@pytest.fixture
def origin(tmp_path: Path) -> str:
    repo = tmp_path / "origin"
    repo.mkdir()
    (repo / "app.py").write_text("old\n")
    (repo / "autopilot.yaml").write_text(CONFIG)
    (repo / "CLAUDE.md").write_text("Use tabs.\n")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", *identity, *args], cwd=repo, check=True)
    return str(repo)


def runner(tmp_path: Path, agent: ScriptedAgent, **kwargs: object) -> ImplementationRunner:
    return ImplementationRunner(
        tmp_path / "home",
        {"claude": agent},
        TreeValidator,
        **kwargs,  # type: ignore[arg-type]
    )


def approve_plan(run: ImplementationRunner, result: Result) -> Result:
    assert result.outcome == "awaiting_approval", result
    assert result.approval and result.approval["kind"] == "plan"
    return run.decide(result.run_id, "approve", result.approval["hash"])


def artifact(result: Result, name: str) -> str:
    assert result.artifacts
    return (result.artifacts / name).read_text()


def test_happy_path_pauses_for_the_plan_then_produces_a_patch(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent()
    first = runner(tmp_path, agent).start("r1", origin, "Fix it")
    assert AgentMode.IMPLEMENT not in agent.calls

    # A new runner object stands in for a restarted process.
    done = approve_plan(runner(tmp_path, agent), first)

    assert done.outcome == "ready_to_publish", done
    assert "+good" in artifact(done, "change.patch")
    assert agent.calls == [
        AgentMode.ANALYSE,
        AgentMode.PLAN,
        AgentMode.IMPLEMENT,
        AgentMode.REVIEW,
    ]
    assert Path(origin, "app.py").read_text() == "old\n"
    assert all("Use tabs." in prompt for prompt in agent.prompts)


def test_plan_can_be_revised_and_stale_decisions_are_ignored(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent()
    run = runner(tmp_path, agent)
    first = run.start("r1", origin, "Fix it")
    assert first.approval

    second = run.decide("r1", "revise", first.approval["hash"], "use a loop")
    assert second.approval and second.approval["plan"] == "plan 2"
    assert "use a loop" in agent.prompts[-1]

    stale = run.decide("r1", "approve", first.approval["hash"])
    assert stale.outcome == "awaiting_approval"
    assert AgentMode.IMPLEMENT not in agent.calls

    assert run.decide("r1", "reject", second.approval["hash"]).outcome == "rejected"


def test_unclear_task_stops_before_planning(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent()
    agent.eligible = False
    result = runner(tmp_path, agent).start("r1", origin, "Do something")
    assert result.outcome == "needs_clarification"
    assert "which?" in result.detail
    assert agent.calls == [AgentMode.ANALYSE]


def test_failed_validation_is_repaired(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent(write("app.py", "bad\n"), write("app.py", "good\n"))
    run = runner(tmp_path, agent)
    done = approve_plan(run, run.start("r1", origin, "Fix it"))
    assert done.outcome == "ready_to_publish", done
    assert agent.calls.count(AgentMode.REPAIR) == 1
    assert agent.calls.count(AgentMode.REVIEW) == 1


@pytest.mark.parametrize(
    "edit", [write("app.py", "bad\n"), lambda _: None], ids=["still-failing", "no-change"]
)
def test_repairs_are_bounded_and_nothing_is_published(
    tmp_path: Path, origin: str, edit: Edit
) -> None:
    agent = ScriptedAgent(edit)
    run = runner(tmp_path, agent)
    done = approve_plan(run, run.start("r1", origin, "Fix it"))
    assert done.outcome == "failed"
    assert "repair limit" in done.detail
    assert agent.calls.count(AgentMode.REPAIR) == 2
    assert done.artifacts and not (done.artifacts / "change.patch").exists()


def test_blocking_review_finding_forces_a_repair(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent(write("app.py", "good\n"), write("app.py", "better\n"))
    finding = {"severity": "major", "file": "app.py", "line": None, "category": "c",
               "explanation": "wrong"}  # fmt: skip
    agent.reviews = [[finding]]
    run = runner(tmp_path, agent, require_plan_approval=False)
    done = run.start("r1", origin, "Fix it")
    assert done.outcome == "ready_to_publish", done
    assert agent.calls.count(AgentMode.REVIEW) == 2
    assert "+better" in artifact(done, "change.patch")


def test_protected_file_needs_a_second_approval(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent(write("package.json", "{}\n"))
    run = runner(tmp_path, agent, require_plan_approval=False)
    paused = run.start("r1", origin, "Add a dependency")
    assert paused.approval and paused.approval["kind"] == "diff"
    assert "package.json" in paused.approval["reasons"][0]
    assert run.decide("r1", "approve", paused.approval["hash"]).outcome == "ready_to_publish"


def test_forbidden_change_fails_without_offering_approval(tmp_path: Path, origin: str) -> None:
    def link_out(workspace: Path) -> None:
        (workspace / "leak").symlink_to("/etc/passwd")

    run = runner(tmp_path, ScriptedAgent(link_out), require_plan_approval=False)
    result = run.start("r1", origin, "x")
    assert result.outcome == "failed"
    assert "unsafe link" in result.detail


def test_usage_limit_parks_and_resumes_at_the_same_step(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent()
    agent.fail_once[AgentMode.IMPLEMENT] = ErrorCategory.USAGE_LIMITED
    run = runner(tmp_path, agent, require_plan_approval=False)
    assert run.start("r1", origin, "x").outcome == "parked"

    done = run.resume("r1")

    assert done.outcome == "ready_to_publish", done
    assert agent.calls.count(AgentMode.PLAN) == 1
    assert agent.calls.count(AgentMode.IMPLEMENT) == 2


def test_crash_mid_edit_restarts_that_step_from_a_clean_tree(tmp_path: Path, origin: str) -> None:
    agent = ScriptedAgent()
    agent.fail_once[AgentMode.IMPLEMENT] = RuntimeError("process died")
    run = runner(tmp_path, agent, require_plan_approval=False)
    with pytest.raises(RuntimeError, match="process died"):
        run.start("r1", origin, "x")

    done = runner(tmp_path, agent, require_plan_approval=False).resume("r1")

    assert done.outcome == "ready_to_publish", done
    assert "half-written" not in artifact(done, "change.patch")


def test_cancel(tmp_path: Path, origin: str) -> None:
    cancel = CancelToken()
    cancel.cancel()
    agent = ScriptedAgent()
    assert runner(tmp_path, agent, cancel=cancel).start("r1", origin, "x").outcome == "cancelled"
    assert agent.calls == []


def test_missing_config_asks_for_it(tmp_path: Path, origin: str) -> None:
    subprocess.run(["git", "rm", "-q", "autopilot.yaml"], cwd=origin, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x"],
        cwd=origin,
        check=True,
    )
    result = runner(tmp_path, ScriptedAgent()).start("r1", origin, "x")
    assert result.outcome == "needs_clarification"


def test_events_record_each_step(tmp_path: Path, origin: str) -> None:
    run = runner(tmp_path, ScriptedAgent(), require_plan_approval=False)
    run.start("r1", origin, "x")
    lines = (tmp_path / "home" / "runs" / "r1" / "events.jsonl").read_text().splitlines()
    events = [json.loads(line) for line in lines]
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    steps = [e["payload"]["node"] for e in events if e["type"] == "step"]
    assert steps == [
        "baseline", "analyse", "plan", "implement", "validate", "review", "policy", "finish",
    ]  # fmt: skip


# A separate process that stops forever in the middle of an edit, to be killed.
DOOMED = """
import importlib.util, sys, time
from pathlib import Path
from autopilot_contracts.agents import AgentMode

spec = importlib.util.spec_from_file_location("helpers", sys.argv[1])
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
home, origin = Path(sys.argv[2]), sys.argv[3]

def hang(workspace):
    (workspace / "half-written").write_text("partial")
    (home / "editing").touch()
    time.sleep(120)

helpers.ImplementationRunner(
    home, {"claude": helpers.ScriptedAgent(hang)}, helpers.TreeValidator,
    require_plan_approval=False,
).start("r1", origin, "x")
"""


def test_killed_process_resumes_without_the_partial_edit(tmp_path: Path, origin: str) -> None:
    home = tmp_path / "home"
    process = subprocess.Popen([sys.executable, "-c", DOOMED, __file__, str(home), origin])
    try:
        deadline = time.monotonic() + 60
        while not (home / "editing").exists():
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(0.05)
    finally:
        process.kill()  # SIGKILL: no chance to clean up
        process.wait()

    agent = ScriptedAgent()
    done = runner(tmp_path, agent, require_plan_approval=False).resume("r1")

    assert done.outcome == "ready_to_publish", done
    assert "half-written" not in artifact(done, "change.patch")
    # Finished steps were not repeated.
    assert agent.calls == [AgentMode.IMPLEMENT, AgentMode.REVIEW]
