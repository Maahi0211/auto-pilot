import json

import pytest
from autopilot_cli.main import app
from autopilot_contracts.agents import AuthState, ProviderStatus
from typer.testing import CliRunner


def fake_probe(*usable: str) -> object:
    def probe(name: str) -> ProviderStatus:
        if name in usable:
            return ProviderStatus(name=name, installed=True, version="1", auth=AuthState.SIGNED_IN)
        return ProviderStatus(name=name, installed=False, detail="not found on PATH")

    return probe


@pytest.mark.parametrize(
    ("usable", "exit_code"),
    [(("claude",), 0), (("codex",), 0), (("claude", "codex"), 0), ((), 7)],
)
def test_one_provider_is_enough(
    monkeypatch: pytest.MonkeyPatch, usable: tuple[str, ...], exit_code: int
) -> None:
    monkeypatch.setattr("autopilot_cli.main.probe_cli", fake_probe(*usable))
    result = CliRunner().invoke(app, ["doctor", "--json"])
    assert result.exit_code == exit_code
    report = json.loads(result.stdout)
    assert report["ready"] is bool(usable)
    assert [p["name"] for p in report["providers"]] == ["claude", "codex"]


def test_human_output(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autopilot_cli.main.probe_cli", fake_probe("claude"))
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "claude" in result.stdout
    assert "not available" in result.stdout
