"""Behaviour every provider must show. Real adapters add a factory to `FACTORIES`."""

import sys
import threading
from collections.abc import Callable
from pathlib import Path

import pytest
from autopilot_contracts.agents import AgentEvent, AgentMode, AgentRequest, ErrorCategory
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import CodingAgentProvider
from autopilot_engine.providers.claude import ClaudeCodeProvider
from autopilot_engine.providers.fake import FakeProvider, Scenario

Factory = Callable[[Scenario, Path], CodingAgentProvider]


def claude_with_stub(scenario: Scenario, directory: Path) -> CodingAgentProvider:
    """The real adapter driving a script that imitates the CLI's stream-json output."""
    init = '{"type":"system","subtype":"init","tools":["Read","StructuredOutput"],"mcp_servers":[]}'
    ok = '{"type":"result","is_error":false,"result":"done","structured_output":{"a":1}}'
    no_output = '{"type":"result","is_error":false,"result":"not json"}'
    limited = '{"type":"result","is_error":true,"api_error_status":429,"result":"limit"}'
    bodies = {
        Scenario.SUCCESS: f"print({ok!r})",
        Scenario.INVALID_OUTPUT: f"print({no_output!r})",
        Scenario.USAGE_LIMIT: f"print({limited!r}); sys.exit(1)",
        Scenario.HANG: "time.sleep(60)",
        Scenario.CRASH: "sys.exit(2)",
    }
    script = directory / "claude-stub"
    script.write_text(
        f"#!{sys.executable}\nimport sys, time\nsys.stdin.read()\n"
        f"print({init!r}, flush=True)\n{bodies[scenario]}\n"
    )
    script.chmod(0o755)
    return ClaudeCodeProvider(executable=str(script))


FACTORIES: dict[str, Factory] = {
    "fake": lambda scenario, _: FakeProvider(scenario),
    "claude": claude_with_stub,
}

EXPECTED = {
    Scenario.SUCCESS: None,
    Scenario.INVALID_OUTPUT: ErrorCategory.INVALID_OUTPUT,
    Scenario.USAGE_LIMIT: ErrorCategory.USAGE_LIMITED,
    Scenario.HANG: ErrorCategory.TIMEOUT,
    Scenario.CRASH: ErrorCategory.CRASHED,
}


def make_request(tmp_path: Path, timeout: float) -> AgentRequest:
    return AgentRequest(
        mode=AgentMode.ANALYSE,
        prompt="p",
        workspace=tmp_path,
        timeout_seconds=timeout,
        output_schema={"type": "object"},
    )


@pytest.fixture(params=sorted(FACTORIES))
def factory(request: pytest.FixtureRequest) -> Factory:
    return FACTORIES[request.param]


@pytest.mark.parametrize("scenario", list(Scenario))
def test_outcomes_are_returned_not_raised(
    factory: Factory, scenario: Scenario, tmp_path: Path
) -> None:
    events: list[AgentEvent] = []
    timeout = 1.0 if scenario is Scenario.HANG else 30.0
    provider = factory(scenario, tmp_path)
    result = provider.run(make_request(tmp_path, timeout), events.append, CancelToken())
    assert result.error_category == EXPECTED[scenario]
    assert result.ok is (scenario is Scenario.SUCCESS)
    assert events, "a provider must emit events"


def test_cancel_stops_a_hanging_run(factory: Factory, tmp_path: Path) -> None:
    cancel = CancelToken()
    threading.Timer(0.5, cancel.cancel).start()
    provider = factory(Scenario.HANG, tmp_path)
    result = provider.run(make_request(tmp_path, 30), lambda _: None, cancel)
    assert result.error_category is ErrorCategory.CANCELLED
    assert result.duration_seconds < 10
