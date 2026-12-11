"""A whole installation on this machine: database, API, runner and stand-in services.

Needs the development database (scripts/dev-db.sh up). Tests are skipped without it.
Uses a separate database, `autopilot_test`, whose contents are destroyed.
"""

import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from autopilot_api import services
from autopilot_api.main import create_app
from autopilot_api.security import Vault
from autopilot_api.settings import Settings, load_settings
from autopilot_cli.main import app as cli
from autopilot_client import ApiClient, load_json
from autopilot_runner.daemon import Daemon
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from stand_ins import (
    GITHUB_TOKEN,
    JIRA_TOKEN,
    REPOSITORY,
    ScriptedAgent,
    ScriptedValidator,
    Services,
    make_remote,
)
from typer.testing import CliRunner, Result

ROOT = Path(__file__).parents[3]
PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def database_url() -> str:
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(ROOT)  # where .env lives
        # So that reading the settings does not create a key file in the real home.
        patch.setenv("AUTOPILOT_SECRET_KEY", Fernet.generate_key().decode())
        try:
            base = make_url(load_settings().database_url)
        except RuntimeError as exc:
            pytest.skip(str(exc))
    admin = create_engine(base, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    try:
        with admin.connect() as connection:
            exists = connection.execute(
                text("select 1 from pg_database where datname = 'autopilot_test'")
            ).scalar()
            if not exists:
                connection.execute(text("create database autopilot_test"))
    except OperationalError:
        pytest.skip("the database is not running (scripts/dev-db.sh up)")
    finally:
        admin.dispose()
    return base.set(database="autopilot_test").render_as_string(hide_password=False)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@dataclass
class Stack:
    url: str
    services: Services
    remote: Path
    home: Path
    settings: Settings
    app: Any
    cli_runner: CliRunner = field(default_factory=CliRunner)

    def ap(self, *args: str, input: str | None = None, code: int = 0) -> Result:
        result = self.cli_runner.invoke(cli, list(args), input=input)
        assert result.exit_code == code, (args, result.exit_code, result.output, result.exception)
        return result

    def api(self) -> ApiClient:
        return ApiClient(self.url, load_json("cli.json")["token"])

    def connect(self) -> None:
        """Sign in, connect Jira and GitHub, add the repository."""
        self.ap("login", "--url", self.url, "--password", PASSWORD)
        self.ap(
            "connect", "jira", "--site", self.services.url, "--email", "sam@example.invalid",
            input=f"{JIRA_TOKEN}\n",
        )  # fmt: skip
        self.ap("connect", "github", input=f"{GITHUB_TOKEN}\n")
        self.ap("repo", "add", REPOSITORY, "--jira-project", "SHOP")

    def runner(self, agent: ScriptedAgent | None = None, name: str = "laptop") -> Daemon:
        token = self.api().post("/runners", {"name": name})["token"]
        return Daemon(
            ApiClient(self.url, token),
            self.home / name,
            {"claude": agent or ScriptedAgent()},
            ScriptedValidator,
            poll_seconds=0.05,
            lease_beat_seconds=0.1,
        )

    def run(self, run_id: str) -> dict[str, Any]:
        return dict(self.api().get(f"/runs/{run_id}"))

    def background(self, work: str) -> None:
        """Run one pass of a scheduler task now."""
        vault: Vault = self.app.state.vault
        session: Session
        with self.app.state.db.sessions() as session:
            if work == "outbox":
                services.send_outbox(session, vault)
            elif work == "poll":
                services.poll_pull_requests(session, vault, self.settings)
            else:
                services.reap(session)

    def sql(self, statement: str) -> list[Any]:
        with self.app.state.db.engine.begin() as connection:
            result = connection.execute(text(statement))
            return list(result) if result.returns_rows else []


@pytest.fixture
def stack(database_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Stack]:
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("drop schema public cascade"))
        connection.execute(text("create schema public"))
    engine.dispose()

    monkeypatch.setenv("AUTOPILOT_HOME", str(tmp_path / "cli-home"))
    fake = Services()
    remote = make_remote(tmp_path / "remotes")
    port = _free_port()
    settings = Settings(
        database_url=database_url,
        secret_key=Fernet.generate_key(),
        github_api=f"{fake.url}/gh",
        git_base=f"file://{tmp_path / 'remotes'}",
        allow_any_jira_url=True,
        port=port,
        background=False,  # tests drive the scheduler themselves
    )
    app = create_app(settings)
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "the API did not start"
        time.sleep(0.02)
    try:
        yield Stack(f"http://127.0.0.1:{port}", fake, remote, tmp_path, settings, app)
    finally:
        server.should_exit = True
        thread.join(timeout=20)
        fake.close()
