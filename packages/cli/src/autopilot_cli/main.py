"""`ap` entry point."""

import shutil
from typing import Annotated

import typer
from autopilot_client import ApiError, Unreachable
from autopilot_contracts.agents import ProviderStatus
from autopilot_engine.docker import find_docker
from autopilot_engine.providers.probe import probe_cli
from rich.table import Table

from autopilot_cli import runner, runs, setup
from autopilot_cli.common import (
    EXIT_UNAVAILABLE,
    Json,
    api_url,
    client,
    console,
    emit,
    handled,
)

app = typer.Typer(no_args_is_help=True, help="Your backlog. On autopilot.")


def _tools() -> dict[str, bool]:
    return {
        "git": shutil.which("git") is not None,
        # Presence of a client only; it does not prove the engine is running.
        "container_runtime": find_docker() is not None,
    }


def _api_state() -> str:
    try:
        api = client()
        api.get("/health")
        return "signed in" if api.get("/auth/status")["authenticated"] else "not signed in"
    except (ApiError, Unreachable):
        return "not reachable"


def _table(providers: list[ProviderStatus], tools: dict[str, bool], api: str) -> Table:
    table = Table("Check", "State", "Version", "Detail")
    for status in providers:
        state = status.auth.value.replace("_", " ") if status.installed else "not available"
        table.add_row(status.name, state, status.version or "-", status.detail)
    for name, found in tools.items():
        table.add_row(name.replace("_", " "), "found" if found else "missing", "-", "")
    table.add_row("api", api, "-", api_url())
    return table


@app.command()
def doctor(as_json: Json = False) -> None:
    """Check coding agents and tools on this machine."""
    providers = [probe_cli(name) for name in ("claude", "codex")]
    tools = _tools()
    ready = any(status.usable for status in providers)
    api = _api_state()
    if as_json:
        emit(
            {
                "ready": ready,
                "providers": [status.model_dump(mode="json") for status in providers],
                "tools": tools,
                "api": api,
            }
        )
    else:
        console.print(_table(providers, tools, api))
        if not ready:
            console.print("No usable coding agent. Install and sign in to Claude Code or Codex.")
    if not ready:
        raise typer.Exit(EXIT_UNAVAILABLE)


def _pause(paused: bool) -> None:
    client().put("/control", {"paused": paused})
    console.print("Paused: runners get no new work" if paused else "Resumed")


@app.command()
@handled
def pause() -> None:
    """Stop handing new work to runners."""
    _pause(True)


@app.command()
@handled
def resume() -> None:
    """Hand out work again."""
    _pause(False)


@app.command(name="open")
def open_portal(
    url: Annotated[str, typer.Option(help="Portal address.")] = "http://127.0.0.1:3000",
) -> None:
    """Open the web portal."""
    typer.launch(url)


app.command()(setup.login)
app.command()(setup.logout)
app.command(name="run")(runs.run_task)
app.add_typer(runs.app, name="runs")
app.add_typer(setup.connect_app, name="connect")
app.add_typer(setup.repo_app, name="repo")
app.add_typer(setup.tasks_app, name="tasks")
app.add_typer(setup.pr_app, name="pr")
app.add_typer(setup.config_app, name="config")
app.add_typer(runner.app, name="runner")


if __name__ == "__main__":
    app()
