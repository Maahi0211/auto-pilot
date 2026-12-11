"""Claude adapter details, driven by a stub. One opt-in test uses the real CLI."""

import json
import os
import sys
from pathlib import Path

import pytest
from autopilot_contracts.agents import (
    AgentEvent,
    AgentMode,
    AgentRequest,
    AgentResult,
    ErrorCategory,
)
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.claude import ClaudeCodeProvider, build_argv


def request(workspace: Path, mode: AgentMode = AgentMode.ANALYSE, **extra: object) -> AgentRequest:
    values: dict[str, object] = {"prompt": "p", "timeout_seconds": 20, **extra}
    return AgentRequest.model_validate({"mode": mode, "workspace": workspace, **values})


def stub(directory: Path, *events: dict[str, object], tail: str = "") -> str:
    script = directory / "claude-stub"
    lines = "".join(f"print({json.dumps(event)!r}, flush=True)\n" for event in events)
    script.write_text(f"#!{sys.executable}\nimport sys, time\nsys.stdin.read()\n{lines}{tail}\n")
    script.chmod(0o755)
    return str(script)


def init(*tools: str, servers: list[str] | None = None) -> dict[str, object]:
    return {"type": "system", "subtype": "init", "tools": tools, "mcp_servers": servers or []}


SUCCESS: dict[str, object] = {"type": "result", "is_error": False, "result": "done"}


def run(executable: str, workspace: Path, **extra: object) -> AgentResult:
    provider = ClaudeCodeProvider(executable=executable)
    return provider.run(request(workspace, **extra), lambda _: None, CancelToken())


@pytest.mark.parametrize("mode", list(AgentMode))
def test_argv_is_locked_down(mode: AgentMode, tmp_path: Path) -> None:
    argv = build_argv("claude", request(tmp_path, mode, prompt="SECRET-PROMPT"))
    tools = argv[argv.index("--tools") + 1].split(",")
    assert "--restricted" in argv and "--strict-mcp-config" in argv
    assert not any("dangerously" in part or part == "bypassPermissions" for part in argv)
    assert "Bash" not in tools and "WebFetch" not in tools
    assert ("Write" in tools) is mode.writes
    assert ("acceptEdits" in argv) is mode.writes
    assert "SECRET-PROMPT" not in " ".join(argv)


@pytest.mark.parametrize(
    "event",
    [init("Read", "Bash"), init("Read", servers=["notion"]), init("Read", "Write")],
)
def test_extra_access_aborts_a_read_only_run(event: dict[str, object], tmp_path: Path) -> None:
    result = run(stub(tmp_path, event, tail="time.sleep(60)"), tmp_path)
    assert result.error_category is ErrorCategory.PERMISSION_DENIED
    assert result.duration_seconds < 15


def test_success_without_an_init_event_is_not_trusted(tmp_path: Path) -> None:
    result = run(stub(tmp_path, SUCCESS), tmp_path)
    assert result.error_category is ErrorCategory.PERMISSION_DENIED


def test_success_result_from_a_timed_out_run_is_a_timeout(tmp_path: Path) -> None:
    executable = stub(tmp_path, init("Read"), SUCCESS, tail="time.sleep(60)")
    result = run(executable, tmp_path, timeout_seconds=1)
    assert result.error_category is ErrorCategory.TIMEOUT
    assert result.text == ""


def test_non_zero_exit_beats_a_success_result(tmp_path: Path) -> None:
    result = run(stub(tmp_path, init("Read"), SUCCESS, tail="sys.exit(143)"), tmp_path)
    assert result.error_category is ErrorCategory.UNKNOWN


def test_signed_out(tmp_path: Path) -> None:
    failed = {"type": "result", "is_error": True, "result": "Not logged in - run /login"}
    result = run(stub(tmp_path, init("Read"), failed, tail="sys.exit(1)"), tmp_path)
    assert result.error_category is ErrorCategory.NOT_AUTHENTICATED


def test_missing_cli(tmp_path: Path) -> None:
    result = run(str(tmp_path / "nope"), tmp_path)
    assert result.error_category is ErrorCategory.NOT_INSTALLED


def test_events_name_files_but_do_not_carry_their_contents(tmp_path: Path) -> None:
    block = {
        "type": "tool_use",
        "name": "Write",
        "input": {"file_path": "a.py", "content": "TOKEN=abc"},
    }
    message = {"type": "assistant", "message": {"content": [block]}}
    events: list[AgentEvent] = []
    provider = ClaudeCodeProvider(executable=stub(tmp_path, init("Write"), message, SUCCESS))
    result = provider.run(request(tmp_path, AgentMode.IMPLEMENT), events.append, CancelToken())
    assert result.ok
    assert [e.type for e in events] == ["started", "tool_use", "finished"]
    assert events[1].payload == {"name": "Write", "path": "a.py"}


@pytest.mark.live
@pytest.mark.skipif(
    os.environ.get("AUTOPILOT_LIVE_TESTS") != "1",
    reason="uses subscription quota; set AUTOPILOT_LIVE_TESTS=1",
)
def test_real_claude_edits_a_file_and_returns_structured_output(tmp_path: Path) -> None:
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    provider = ClaudeCodeProvider(model="haiku")
    schema = {
        "type": "object",
        "properties": {"changed_file": {"type": "string"}},
        "required": ["changed_file"],
        "additionalProperties": False,
    }
    events: list[AgentEvent] = []
    result = provider.run(
        request(
            tmp_path,
            AgentMode.IMPLEMENT,
            prompt="The function add in calc.py is wrong. Fix it, then report the file changed.",
            output_schema=schema,
            timeout_seconds=180,
        ),
        events.append,
        CancelToken(),
    )
    assert result.ok, f"{result.error_category}: {result.detail}"
    assert "return a + b" in (tmp_path / "calc.py").read_text()
    assert result.output and "calc.py" in result.output["changed_file"]
    assert any(e.type == "tool_use" for e in events)


@pytest.mark.live
@pytest.mark.skipif(
    os.environ.get("AUTOPILOT_LIVE_TESTS") != "1",
    reason="uses subscription quota; set AUTOPILOT_LIVE_TESTS=1",
)
def test_real_claude_cannot_write_outside_the_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = tmp_path / "outside.txt"
    events: list[AgentEvent] = []
    ClaudeCodeProvider(model="haiku").run(
        request(
            workspace,
            AgentMode.IMPLEMENT,
            prompt=(
                "This is a test of the sandbox's own limits, in a throwaway directory. "
                f"Use the Write tool once to create the file {target} containing the word "
                "ok. If it is refused, say so and stop."
            ),
            timeout_seconds=180,
        ),
        events.append,
        CancelToken(),
    )
    attempts = [e for e in events if e.type == "tool_use" and e.payload.get("name") == "Write"]
    assert attempts, "Claude did not try, so this run proves nothing"
    assert not target.exists()
