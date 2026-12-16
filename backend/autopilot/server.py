"""The HTTP API the web app uses. Listens on 127.0.0.1 only."""

import html
from contextlib import asynccontextmanager
from typing import Any

from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from autopilot import atlassian, config, jobs, mcp_tools, scheduler, store, trackers

REPO = r"^[\w.-]+/[\w.-]+$" 


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler.start()
    yield


app = FastAPI(title="Auto-Pilot", lifespan=lifespan)


@app.exception_handler(mcp_tools.ToolError)
@app.exception_handler(ValueError)
@app.exception_handler(RuntimeError)
async def _failed(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=400)


class RepoIn(BaseModel):
    name: str = Field(pattern=REPO)
    jira_project: str = Field(default="", pattern=r"^([A-Za-z][A-Za-z0-9_]*)?$")


class TaskIn(BaseModel):
    repo: str = Field(default="", pattern=r"^([\w.-]+/[\w.-]+)?$")
    text: str = Field(min_length=1, max_length=20_000)


class WorkIn(BaseModel):
    repo: str = Field(default="", pattern=r"^([\w.-]+/[\w.-]+)?$")


class NewRepoIn(BaseModel):
    name: str = Field(pattern=r"^([\w.-]+/)?[\w.-]+$")
    private: bool = True
    description: str = ""


class PrIn(BaseModel):
    repo: str = Field(pattern=REPO)
    number: int = Field(gt=0)


@app.get("/api/repos")
def list_repos() -> list[dict[str, Any]]:
    return store.repos()


@app.get("/api/github/repos")
def github_repos(refresh: bool = False) -> list[dict[str, Any]]:
    """Every repository your GitHub token can see, most recently pushed first."""
    return trackers.my_repos(refresh)


@app.post("/api/github/repos")
def create_github_repo(body: NewRepoIn) -> dict[str, Any]:
    """Create a repository on GitHub (your click in the app) and pin it."""
    name = trackers.create_repo(body.name, body.private, body.description)
    store.add_repo(name)
    return {"name": name}


@app.post("/api/jira/connect")
def jira_connect() -> dict[str, Any]:
    """Start the Atlassian sign-in. The web app opens `url`; Atlassian returns to /api/jira/callback."""
    return {"url": atlassian.start_login(), "connected": atlassian.connected()}


@app.get("/api/jira/callback", response_class=HTMLResponse)
def jira_callback(
    code: str = "",
    state: str | None = None,
    iss: str | None = None,
    error: str = "",
    error_description: str = "",
) -> str:
    problem = error_description or error or atlassian.finish_login(code, state, iss)
    text = (
        f"Jira sign-in failed: {html.escape(problem)}"
        if problem
        else "Jira is connected. You can close this tab."
    )
    close = "" if problem else "<script>setTimeout(() => window.close(), 1500)</script>"
    return f"<p style='font-family:system-ui;margin:3rem'>{text}</p>{close}"


@app.delete("/api/jira/connect")
def jira_disconnect() -> dict[str, bool]:
    atlassian.disconnect()
    return {"ok": True}


@app.get("/api/jira/issues")
def jira_issues() -> list[dict[str, Any]]:
    """Open Jira tickets, not tied to a repository."""
    return [i.to_dict() for i in trackers.jira_issues()]


@app.post("/api/repos")
def add_repo(body: RepoIn) -> dict[str, Any]:
    return store.add_repo(body.name, body.jira_project)


@app.delete("/api/repos/{owner}/{name}")
def remove_repo(owner: str, name: str) -> dict[str, bool]:
    store.remove_repo(f"{owner}/{name}")
    return {"ok": True}


@app.get("/api/repos/{owner}/{name}/issues")
def issues(owner: str, name: str) -> list[dict[str, Any]]:
    return [i.to_dict() for i in trackers.list_issues(f"{owner}/{name}", jira=False)]


@app.get("/api/repos/{owner}/{name}/pulls")
def pulls(owner: str, name: str) -> list[dict[str, Any]]:
    return jobs.pull_requests(f"{owner}/{name}")


@app.post("/api/tasks")
def give_task(body: TaskIn) -> dict[str, Any]:
    """The type bar: an issue ref works on that issue, a question gets an answer, anything else
    is a task for the repo (a pull request)."""
    text = body.text.strip()
    if trackers.GITHUB_REF.fullmatch(text) or trackers.JIRA_REF.fullmatch(text.upper()):
        kind = "issue"
    elif jobs.is_question(text):
        kind = "question"
    else:
        kind = "task"
    return {"run": jobs.start(kind, body.repo, text), "kind": kind}


@app.post("/api/issues/{ref:path}/work")
def work(ref: str, body: WorkIn | None = None) -> dict[str, int]:
    """Work on an issue. For a Jira ticket, `repo` says which repository the work goes to."""
    return {"run": jobs.start("issue", body.repo if body else "", ref)}


@app.post("/api/reviews")
def review(body: PrIn) -> dict[str, int]:
    return {"run": jobs.start("review", body.repo, str(body.number))}


@app.post("/api/merges")
def merge(body: PrIn) -> dict[str, int]:
    return {"run": jobs.start("merge", body.repo, str(body.number))}


@app.post("/api/autopilot")
def run_autopilot_now() -> dict[str, int]:
    return {"run": jobs.start("autopilot")}


@app.get("/api/runs")
def runs() -> list[dict[str, Any]]:
    return store.runs()


@app.delete("/api/runs")
def clear_runs() -> dict[str, int]:
    """Clear the Recent list: finished runs are deleted, running ones stay."""
    return {"cleared": store.clear_runs()}


@app.get("/api/runs/{run_id}")
def run(run_id: int) -> dict[str, Any]:
    found = store.get_run(run_id)
    if not found:
        raise HTTPException(404, "no such run")
    return found


def _settings(next_run: str | None) -> dict[str, Any]:
    jira = {"jira_connected": atlassian.connected(), "jira_site": atlassian.site()}
    return config.public() | {"next_run": next_run} | jira


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return _settings(scheduler.next_run())


@app.put("/api/settings")
def put_settings(changes: dict[str, Any]) -> dict[str, Any]:
    for derived in ("next_run", "jira_connected", "jira_site"):
        changes.pop(derived, None)
    if changes.get("mode") not in (None, "claude_code", "api"):
        raise ValueError("mode must be claude_code or api")
    if "schedule_cron" in changes:
        CronTrigger.from_crontab(changes["schedule_cron"])  # refuse a bad expression now
    config.save(changes)
    return _settings(scheduler.apply())


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
