"""Files under `~/.autopilot` (override with AUTOPILOT_HOME)."""

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_API_URL = "http://127.0.0.1:8000"


def home() -> Path:
    return Path(os.environ.get("AUTOPILOT_HOME") or Path.home() / ".autopilot")


def load_json(name: str) -> dict[str, Any]:
    try:
        data = json.loads((home() / name).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_secret_json(name: str, data: dict[str, Any]) -> Path:
    """Write a file only the current user can read."""
    path = home() / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as handle:
        json.dump(data, handle)
    path.chmod(0o600)
    return path
