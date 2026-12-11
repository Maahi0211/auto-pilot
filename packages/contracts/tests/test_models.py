from datetime import datetime
from pathlib import Path

import pytest
from autopilot_contracts.agents import AgentMode, AgentRequest, AuthState, ProviderStatus
from autopilot_contracts.events import EventEnvelope, ReviewFinding, Severity
from pydantic import ValidationError


def test_only_implement_and_repair_may_write() -> None:
    assert {m.value for m in AgentMode if m.writes} == {"implement", "repair"}


def test_request_rejects_empty_prompt_and_unknown_fields(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        AgentRequest(mode=AgentMode.PLAN, prompt="", workspace=tmp_path, timeout_seconds=1)
    with pytest.raises(ValidationError):
        AgentRequest.model_validate(
            {"mode": "plan", "prompt": "x", "workspace": ".", "timeout_seconds": 1, "yolo": True}
        )


def test_signed_out_provider_is_not_usable() -> None:
    assert not ProviderStatus(name="a", installed=True, auth=AuthState.SIGNED_OUT).usable
    assert ProviderStatus(name="a", installed=True, auth=AuthState.UNKNOWN).usable
    assert not ProviderStatus(name="a", installed=False).usable


def test_event_needs_positive_sequence_and_aware_time() -> None:
    with pytest.raises(ValidationError):
        EventEnvelope(run_id="r", seq=0, type="log")
    with pytest.raises(ValidationError):
        EventEnvelope(run_id="r", seq=1, type="log", at=datetime(2026, 1, 1))


@pytest.mark.parametrize(
    ("severity", "blocks"),
    [("blocker", True), ("major", True), ("minor", False), ("info", False)],
)
def test_which_findings_block(severity: str, blocks: bool) -> None:
    finding = ReviewFinding(severity=Severity(severity), file="a.py", category="c", explanation="e")
    assert finding.blocks_publishing is blocks
