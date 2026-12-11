"""Configuration from the environment. Nothing here is a coding-agent credential."""

import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: bytes  # encrypts stored Jira and GitHub tokens
    github_api: str = "https://api.github.com"
    git_base: str = "https://github.com"
    allow_any_jira_url: bool = False  # only for tests against a stand-in server
    host: str = "127.0.0.1"
    port: int = 8000
    background: bool = True


def _dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    return {key.strip(): value.strip() for key, value in pairs if not key.startswith("#")}


def _secret_key(env: dict[str, str]) -> bytes:
    if key := env.get("AUTOPILOT_SECRET_KEY"):
        return key.encode()
    directory = Path(env.get("AUTOPILOT_HOME") or Path.home() / ".autopilot")
    path = directory / "secret.key"
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(Fernet.generate_key())
    return path.read_bytes().strip()


def load_settings() -> Settings:
    env = _dotenv(Path(".env")) | dict(os.environ)
    url = env.get("AUTOPILOT_DATABASE_URL")
    if not url:
        password = env.get("POSTGRES_PASSWORD")
        if not password:
            raise RuntimeError("set AUTOPILOT_DATABASE_URL, or run scripts/dev-db.sh first")
        url = f"postgresql+psycopg://autopilot:{password}@127.0.0.1:5432/autopilot"
    return Settings(
        database_url=url,
        secret_key=_secret_key(env),
        github_api=env.get("AUTOPILOT_GITHUB_API", Settings.github_api),
        git_base=env.get("AUTOPILOT_GIT_BASE", Settings.git_base),
        port=int(env.get("AUTOPILOT_API_PORT", "8000")),
    )
