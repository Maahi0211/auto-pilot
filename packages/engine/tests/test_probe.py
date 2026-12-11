"""Probes run against stub executables, never the real CLIs."""

from pathlib import Path

import pytest
from autopilot_contracts.agents import AuthState
from autopilot_engine.providers.probe import probe_cli


def stub(directory: Path, name: str, body: str) -> dict[str, str]:
    path = directory / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return {"PATH": str(directory)}


def claude_stub(directory: Path, auth_output: str) -> dict[str, str]:
    body = f'if [ "$1" = "--version" ]; then echo "9.9.9"; else echo \'{auth_output}\'; fi'
    return stub(directory, "claude", body)


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ('{"loggedIn": true, "email": "person@example.com"}', AuthState.SIGNED_IN),
        ('{"loggedIn": false}', AuthState.SIGNED_OUT),
        ("garbage", AuthState.UNKNOWN),
        ("[]", AuthState.UNKNOWN),
    ],
)
def test_claude_auth_states(tmp_path: Path, output: str, expected: AuthState) -> None:
    status = probe_cli("claude", claude_stub(tmp_path, output))
    assert (status.installed, status.version, status.auth) == (True, "9.9.9", expected)
    assert "example.com" not in status.model_dump_json()


def test_missing_cli(tmp_path: Path) -> None:
    status = probe_cli("codex", {"PATH": str(tmp_path)})
    assert not status.installed
    assert status.detail == "not found on PATH"


def test_broken_symlink_is_explained(tmp_path: Path) -> None:
    (tmp_path / "codex").symlink_to(tmp_path / "gone")
    status = probe_cli("codex", {"PATH": str(tmp_path)})
    assert not status.installed
    assert "points to a missing file" in status.detail


def test_cli_that_fails_to_start(tmp_path: Path) -> None:
    status = probe_cli("codex", stub(tmp_path, "codex", "exit 1"))
    assert not status.installed


def test_unknown_provider_name() -> None:
    with pytest.raises(ValueError):
        probe_cli("rm")
