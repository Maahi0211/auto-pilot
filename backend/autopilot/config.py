"""Settings, kept in one JSON file in the data folder (~/.autopilot by default).

Secrets (tokens, API key) live only in that file or in environment variables.
They are never sent back to the browser: see `public()`.
"""

import json
import os
from pathlib import Path
from typing import Any

HOME = Path(os.environ.get("AUTOPILOT_HOME", Path.home() / ".autopilot"))

DEFAULTS: dict[str, Any] = {
    "mode": "claude_code",  # claude_code (uses the `claude` CLI) or api (uses an API key)
    "model": "claude-opus-5-5",  # used in api mode; Claude Code uses its own default
    "anthropic_api_key": "",
    "github_token": "",
    "jira_jql": "statusCategory != Done ORDER BY updated DESC",  # which tickets the Jira tab shows
    "schedule_enabled": False,
    "schedule_cron": "0 9 * * 1-5",  # 09:00 on weekdays
    "schedule_max_issues": 2,
}
SECRETS = ("anthropic_api_key", "github_token")  # Jira signs in with OAuth: see atlassian.py
ENV = {
    "anthropic_api_key": "ANTHROPIC_API_KEY",
    "github_token": "GITHUB_TOKEN",
}


def _file() -> Path:
    return HOME / "settings.json"


def load() -> dict[str, Any]:
    saved = json.loads(_file().read_text()) if _file().exists() else {}
    settings = DEFAULTS | {k: v for k, v in saved.items() if k in DEFAULTS}  # old keys are ignored
    for key, var in ENV.items():
        if not settings.get(key) and os.environ.get(var):
            settings[key] = os.environ[var]
    return settings


def save(changes: dict[str, Any]) -> dict[str, Any]:
    saved = json.loads(_file().read_text()) if _file().exists() else {}
    saved = {k: v for k, v in saved.items() if k in DEFAULTS}  # drops settings that no longer exist
    for key, value in changes.items():
        if key not in DEFAULTS:
            raise ValueError(f"unknown setting: {key}")
        if key in SECRETS and value in (None, "********"):
            continue  # unchanged secret
        saved[key] = value
    HOME.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps(saved, indent=2))
    try:
        _file().chmod(0o600)
    except OSError:
        pass
    return load()


def public(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Settings safe to show: secrets become '********' or ''."""
    settings = settings or load()
    return {k: ("********" if settings[k] else "") if k in SECRETS else v for k, v in settings.items()}
