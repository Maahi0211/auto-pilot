"""Detect installed coding CLIs without reading any credential or account detail."""

import json
import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from autopilot_contracts.agents import AuthState, ProviderStatus

from autopilot_engine.process import Ending, ProcessResult, run_process, scrubbed_env

_PROBE_TIMEOUT = 20.0


def _broken_link(name: str, search_path: str) -> Path | None:
    for directory in filter(None, search_path.split(os.pathsep)):
        candidate = Path(directory) / name
        if candidate.is_symlink() and not candidate.exists():
            return candidate
    return None


def _call(argv: list[str], env: Mapping[str, str]) -> ProcessResult | None:
    try:
        result = run_process(argv, cwd=Path.home(), env=env, timeout_seconds=_PROBE_TIMEOUT)
    except OSError:
        return None
    return result if result.ending is Ending.EXITED else None


def _claude_auth(executable: str, env: Mapping[str, str]) -> AuthState:
    result = _call([executable, "auth", "status"], env)
    if result is None:
        return AuthState.UNKNOWN
    try:
        # Only this one field is read; the rest of the output identifies the account.
        logged_in = json.loads(result.stdout)["loggedIn"]
    except (ValueError, KeyError, TypeError):
        return AuthState.UNKNOWN
    return AuthState.SIGNED_IN if logged_in is True else AuthState.SIGNED_OUT


def _codex_auth(executable: str, env: Mapping[str, str]) -> AuthState:
    # Not yet verified against a working install (AP-0005), so a failure means "unknown".
    result = _call([executable, "login", "status"], env)
    if result is not None and result.returncode == 0:
        return AuthState.SIGNED_IN
    return AuthState.UNKNOWN


def probe_cli(name: str, env: Mapping[str, str] | None = None) -> ProviderStatus:
    """Probe `claude` or `codex`."""
    if name not in ("claude", "codex"):
        raise ValueError(f"unknown provider: {name}")
    env = scrubbed_env() if env is None else env
    search_path = env.get("PATH", "")
    executable = shutil.which(name, path=search_path)
    if executable is None:
        broken = _broken_link(name, search_path)
        detail = f"{broken} points to a missing file" if broken else "not found on PATH"
        return ProviderStatus(name=name, installed=False, detail=detail)

    version = _call([executable, "--version"], env)
    if version is None or version.returncode != 0:
        return ProviderStatus(name=name, installed=False, detail="`--version` failed")

    auth = _claude_auth if name == "claude" else _codex_auth
    lines = version.stdout.strip().splitlines()
    return ProviderStatus(
        name=name,
        installed=True,
        version=lines[0] if lines else None,
        auth=auth(executable, env),
    )
