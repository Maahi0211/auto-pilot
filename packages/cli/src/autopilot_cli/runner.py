"""`ap runner ...`: the process that does the work on this machine."""

import logging
import os
import signal
import socket
import subprocess
import sys
from typing import Annotated

import typer
from autopilot_client import ApiClient, home, load_json, save_secret_json
from autopilot_engine.providers.claude import ClaudeCodeProvider
from autopilot_runner.daemon import Daemon

from autopilot_cli.common import (
    EXIT_CONFLICT,
    EXIT_UNAVAILABLE,
    Json,
    api_url,
    client,
    console,
    emit,
    fail,
    handled,
)

app = typer.Typer(no_args_is_help=True, help="Run jobs on this machine.")


def _pid() -> int | None:
    """The running runner's process id, if there is one."""
    try:
        pid = int((home() / "runner.pid").read_text())
    except (OSError, ValueError):
        return None
    # The number may have been reused by an unrelated process.
    command = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, check=False
    ).stdout
    return pid if "runner" in command and "start" in command else None


@app.command()
@handled
def register(name: Annotated[str | None, typer.Option(help="Runner name.")] = None) -> None:
    """Give this machine its own token. You must be signed in."""
    runner = client().post("/runners", {"name": name or socket.gethostname()})
    save_secret_json(
        "runner.json", {"api_url": api_url(), "token": runner["token"], "name": runner["name"]}
    )
    console.print(f"Registered runner {runner['name']}")


@app.command()
@handled
def start(
    detach: Annotated[bool, typer.Option(help="Run in the background.")] = False,
    model: Annotated[str | None, typer.Option(help="Claude model to use.")] = None,
) -> None:
    """Wait for jobs and run them. Ctrl-C stops it; unfinished runs resume later."""
    if pid := _pid():
        raise fail(f"a runner is already running (process {pid})", EXIT_CONFLICT)
    if not load_json("runner.json").get("token"):
        register(None)
    if detach:
        log_path = home() / "runner.log"
        argv = [sys.executable, "-m", "autopilot_cli.main", "runner", "start"]
        if model:
            argv += ["--model", model]
        with log_path.open("a") as log_file:
            process = subprocess.Popen(
                argv, stdout=log_file, stderr=log_file, start_new_session=True
            )
        console.print(f"Runner started (process {process.pid}). Log: {log_path}")
        return

    settings = load_json("runner.json")
    provider = ClaudeCodeProvider(model=model)
    if not provider.probe().usable:
        raise fail("Claude Code is not installed or not signed in", EXIT_UNAVAILABLE)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    daemon = Daemon(ApiClient(settings["api_url"], settings["token"]), home(), {"claude": provider})
    daemon.heartbeat()  # fails early if the token was revoked or the API is down
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: daemon.stop())
    (home() / "runner.pid").write_text(str(os.getpid()))
    console.print(f"Runner {settings['name']} is waiting for jobs")
    try:
        daemon.run_forever(lambda job: console.print(f"Working on {job.run_id} {job.task_key}"))
    finally:
        (home() / "runner.pid").unlink(missing_ok=True)


@app.command()
def stop() -> None:
    """Stop the runner on this machine."""
    pid = _pid()
    if pid is None:
        console.print("No runner is running")
        return
    os.kill(pid, signal.SIGTERM)
    console.print(f"Asked process {pid} to stop")


@app.command()
@handled
def status(as_json: Json = False) -> None:
    pid = _pid()
    registered = load_json("runner.json").get("name")
    data = {"running": pid is not None, "pid": pid, "name": registered}
    if as_json:
        emit(data)
    else:
        state = f"running (process {pid})" if pid else "not running"
        console.print(f"{registered or 'not registered'}: {state}")
