"""`ap run` and `ap runs ...`."""

import json
import time
import uuid
from typing import Annotated, Any

import typer
from autopilot_client import ApiClient

from autopilot_cli.common import (
    EXIT_FAILED,
    EXIT_USAGE,
    EXIT_WAITING,
    Json,
    NoInput,
    clean,
    client,
    console,
    emit,
    fail,
    handled,
    interactive,
    table,
)

app = typer.Typer(no_args_is_help=True, help="Inspect and control runs.")

_FINISHED = ("pr_created", "needs_clarification", "failed", "rejected", "cancelled")
Yes = Annotated[bool, typer.Option("--yes", "-y", help="Do not ask for confirmation.")]


def _line(event: dict[str, Any]) -> str | None:
    kind, payload = event["type"], event["payload"]
    if kind == "step":
        return f"[bold cyan]▸ {clean(str(payload.get('node', '')))}[/]"
    if kind == "agent.text":
        return f"  {clean(str(payload.get('text', '')))[:400]}"
    if kind == "agent.tool_use":
        detail = " ".join(str(v) for k, v in payload.items() if k != "name")
        return f"  [dim]{clean(str(payload.get('name', '')))} {clean(detail)[:200]}[/]"
    if kind == "validation":
        return "  checks passed" if payload.get("passed") else "  [yellow]checks failed[/]"
    if kind == "review":
        findings = payload.get("findings", [])
        return f"  review: {len(findings)} finding(s)"
    if kind == "pull_request":
        return f"  draft pull request: {clean(str(payload.get('url', '')))}"
    return None


def _print_events(api: ApiClient, run_id: str, after: int) -> int:
    for event in api.get(f"/runs/{run_id}/events", after=after):
        after = event["seq"]
        if line := _line(event):
            console.print(line, highlight=False)
    return after


def _show_approval(run: dict[str, Any]) -> None:
    approval = run["approval"]
    if approval["kind"] == "plan":
        console.rule("Proposed plan")
        console.print(clean(approval["content"]), highlight=False)
    else:
        console.rule("This change needs your approval")
        console.print(clean(approval["content"]), highlight=False)
        console.print(clean(run["artifacts"].get("change.patch", "")), highlight=False)
    console.rule()


def _answer(api: ApiClient, run: dict[str, Any], action: str, comment: str = "") -> None:
    api.post(
        f"/runs/{run['id']}/{action}",
        {"content_hash": run["approval"]["hash"], "comment": comment},
    )


def _ask(api: ApiClient, run: dict[str, Any]) -> bool:
    """Prompt for a decision. False means leave it waiting."""
    _show_approval(run)
    choice = typer.prompt("approve, revise, reject or later", default="later").strip().lower()
    if choice == "revise":
        _answer(api, run, "revise", typer.prompt("What should change?"))
    elif choice in ("approve", "reject"):
        _answer(api, run, choice)
    else:
        return False
    return True


def follow(api: ApiClient, run_id: str, *, ask: bool, plan_only: bool = False) -> None:
    """Print progress until the run finishes or waits for a person."""
    after = 0
    queued_since: float | None = None
    warned = False
    status = ""
    while True:
        run = api.get(f"/runs/{run_id}")
        after = _print_events(api, run_id, after)
        if run["status"] != status:
            status = run["status"]
            console.print(f"[dim]{run_id} is {status.replace('_', ' ')}[/]")
        if status != "queued":
            queued_since = None
        elif queued_since is None:
            queued_since = time.monotonic()
        elif not warned and time.monotonic() - queued_since > 5:
            warned = True
            if not any(r["online"] for r in api.get("/runners")):
                console.print("[yellow]No runner is online. Start one: ap runner start[/]")
        if status == "awaiting_approval":
            if plan_only or not ask or not _ask(api, run):
                if plan_only or not ask:
                    _show_approval(run)
                console.print(f"Answer with: ap runs approve {run_id}")
                raise typer.Exit(EXIT_WAITING)
            continue
        if status in _FINISHED:
            _summary(run)
            if status != "pr_created":
                raise typer.Exit(EXIT_FAILED)
            return
        time.sleep(1)


def _summary(run: dict[str, Any]) -> None:
    console.print(f"{run['id']}  {run['task_key']}  {run['status'].replace('_', ' ')}")
    if run["detail"]:
        console.print(clean(run["detail"]), highlight=False)
    if run["pr_url"]:
        console.print(f"Pull request: {clean(run['pr_url'])}")


@handled
def run_task(
    task_key: Annotated[str, typer.Argument(help="Jira issue key, e.g. PROJ-101.")],
    agent: Annotated[str, typer.Option(help="Coding agent.")] = "claude",
    plan_only: Annotated[bool, typer.Option(help="Stop once there is a plan to read.")] = False,
    approve_plan: Annotated[
        bool, typer.Option("--plan-approval/--no-plan-approval", help="Pause on the plan.")
    ] = True,
    detach: Annotated[bool, typer.Option(help="Start and return at once.")] = False,
    as_json: Json = False,
    no_input: NoInput = False,
) -> None:
    """Implement a Jira issue and open a draft pull request."""
    if agent != "claude":
        raise fail("only the claude agent is supported so far (Codex is deferred)", EXIT_USAGE)
    if plan_only and not approve_plan:
        raise fail("--plan-only needs plan approval", EXIT_USAGE)
    api = client()
    run = api.post(
        "/runs",
        {"task_key": task_key, "require_plan_approval": approve_plan},
        headers={"Idempotency-Key": uuid.uuid4().hex},
    )
    if as_json:
        emit(run)
        return
    console.print(f"Started {run['id']} for {run['task_key']}: {clean(run['title'])}")
    if not detach:
        follow(api, run["id"], ask=interactive(no_input), plan_only=plan_only)


@app.command("list")
@handled
def list_runs(as_json: Json = False) -> None:
    """Recent runs."""
    runs = client().get("/runs")
    if as_json:
        emit(runs)
        return
    table(
        ["Run", "Task", "Status", "Step", "Title"],
        [[r["id"], r["task_key"], r["status"], r["step"], r["title"]] for r in runs],
        "No runs yet.",
    )


@app.command()
@handled
def show(run_id: str, as_json: Json = False) -> None:
    """One run, with what it is waiting for."""
    run = client().get(f"/runs/{run_id}")
    if as_json:
        emit(run)
        return
    _summary(run)
    if run["approval"]:
        _show_approval(run)
    for name, content in run["artifacts"].items():
        if name.startswith("review-"):
            for finding in json.loads(content):
                text = f"{finding['severity']}: {finding['file']} {finding['explanation']}"
                console.print(clean(text), highlight=False)


@app.command()
@handled
def logs(
    run_id: str,
    follow_: Annotated[bool, typer.Option("--follow", "-f", help="Keep printing.")] = False,
    as_json: Json = False,
) -> None:
    """What the run has done."""
    api = client()
    if as_json:
        emit(api.get(f"/runs/{run_id}/events"))
    elif follow_:
        follow(api, run_id.upper(), ask=False)
    else:
        _print_events(api, run_id, 0)


def _decide(run_id: str, action: str, comment: str, yes: bool, no_input: bool) -> None:
    api = client()
    run = api.get(f"/runs/{run_id}")
    if not run["approval"]:
        raise fail(f"{run['id']} is not waiting for approval", 5)
    if not yes:
        if not interactive(no_input):
            raise fail("pass --yes to answer without a prompt", EXIT_USAGE)
        _show_approval(run)
        typer.confirm(f"{action.title()} this {run['approval']['kind']}?", abort=True)
    _answer(api, run, action, comment)
    console.print(f"{run['id']}: {action} recorded")


@app.command()
@handled
def approve(run_id: str, yes: Yes = False, no_input: NoInput = False) -> None:
    """Approve the waiting plan or change."""
    _decide(run_id, "approve", "", yes, no_input)


@app.command()
@handled
def reject(run_id: str, comment: str = "", yes: Yes = False, no_input: NoInput = False) -> None:
    """Reject it and end the run."""
    _decide(run_id, "reject", comment, yes, no_input)


@app.command()
@handled
def revise(
    run_id: str,
    comment: Annotated[str, typer.Option(help="What should change.")],
    yes: Yes = False,
    no_input: NoInput = False,
) -> None:
    """Ask for changes."""
    _decide(run_id, "revise", comment, yes, no_input)


@app.command()
@handled
def cancel(run_id: str) -> None:
    """Stop a run."""
    run = client().post(f"/runs/{run_id}/cancel")
    waiting = " (stopping)" if run["status"] == "running" else ""
    console.print(f"{run['id']}: {run['status']}{waiting}")


@app.command()
@handled
def retry(run_id: str) -> None:
    """Start a new run for the same issue."""
    run = client().post(f"/runs/{run_id}/retry")
    console.print(f"Started {run['id']} for {run['task_key']}")
