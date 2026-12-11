"""Everything the owner can do from the CLI or the portal."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Annotated, Any

from autopilot_contracts.config_file import ConfigError, parse_config
from autopilot_contracts.states import RunStatus
from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from autopilot_api import models as m
from autopilot_api import services, views
from autopilot_api.github import GitHub
from autopilot_api.jira import Jira, check_site_url
from autopilot_api.routes.deps import Config, Db, Secrets, require_user
from autopilot_api.security import hash_token, new_token
from autopilot_api.services import ServiceError, audit

router = APIRouter(dependencies=[Depends(require_user)])

_PROJECT = r"^[A-Z][A-Z0-9_]+$"
_FULL_NAME = r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"
_ONLINE = timedelta(seconds=45)


# integrations


class JiraConnect(BaseModel):
    site_url: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=200)
    api_token: SecretStr = Field(min_length=1)


class GitHubConnect(BaseModel):
    token: SecretStr = Field(min_length=1)


def _save(session: Db, kind: str, config: dict[str, Any], secret: str) -> None:
    session.merge(m.Integration(kind=kind, config=config, secret=secret, updated_at=m.now()))
    audit(session, "integration.connect", kind)
    session.commit()


@router.get("/integrations")
def integrations(session: Db) -> dict[str, Any]:
    rows = {row.kind: row.config for row in session.scalars(select(m.Integration))}
    return {"jira": rows.get("jira"), "github": rows.get("github")}


@router.put("/integrations/jira")
def connect_jira(body: JiraConnect, session: Db, vault: Secrets, settings: Config) -> Any:
    site = check_site_url(body.site_url, settings.allow_any_jira_url)
    token = body.api_token.get_secret_value().strip()
    name = Jira(site, body.email.strip(), token).myself()  # prove it works before saving
    config = {"site_url": site, "email": body.email.strip(), "account": name}
    _save(session, "jira", config, vault.seal(token))
    return config


@router.put("/integrations/github")
def connect_github(body: GitHubConnect, session: Db, vault: Secrets, settings: Config) -> Any:
    token = body.token.get_secret_value().strip()
    config = {"account": GitHub(settings.github_api, token).login()}
    _save(session, "github", config, vault.seal(token))
    return config


@router.delete("/integrations/{kind}")
def disconnect(kind: str, session: Db) -> dict[str, bool]:
    if row := session.get(m.Integration, kind):
        session.delete(row)
        audit(session, "integration.disconnect", kind)
        session.commit()
    return {"ok": True}


@router.get("/integrations/github/repositories")
def github_repositories(session: Db, vault: Secrets, settings: Config) -> list[str]:
    return services.github_client(session, vault, settings).repositories()


# repositories


class RepositoryAdd(BaseModel):
    full_name: str = Field(pattern=_FULL_NAME)
    jira_project_key: str = Field(pattern=_PROJECT)
    default_branch: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
    review_status: str = Field(default="In Review", min_length=1, max_length=100)
    config_yaml: str | None = None


class RepositoryEdit(BaseModel):
    jira_project_key: str | None = Field(default=None, pattern=_PROJECT)
    default_branch: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
    review_status: str | None = Field(default=None, min_length=1, max_length=100)
    config_yaml: str | None = None


def _checked_config(text: str | None) -> str | None:
    if not text or not text.strip():
        return None
    try:
        parse_config(text)
    except ConfigError as exc:
        raise ServiceError(422, str(exc)) from exc
    return text


def _repository(session: Session, repository_id: int) -> m.Repository:
    repo = session.get(m.Repository, repository_id)
    if repo is None or not repo.active:
        raise ServiceError(404, "no such repository")
    return repo


def _check_project_free(session: Session, key: str, ignore: int | None = None) -> None:
    other = session.scalar(
        select(m.Repository).where(m.Repository.active, m.Repository.jira_project_key == key)
    )
    if other and other.id != ignore:
        raise ServiceError(409, f"Jira project {key} is already mapped to {other.full_name}")


@router.get("/repositories")
def repositories(session: Db) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.Repository).where(m.Repository.active).order_by(m.Repository.full_name)
    )
    return [views.repository(row) for row in rows]


@router.post("/repositories", status_code=201)
def add_repository(
    body: RepositoryAdd, session: Db, vault: Secrets, settings: Config
) -> dict[str, Any]:
    github = services.github_client(session, vault, settings)
    info = github.repository(body.full_name)
    full_name = info["full_name"]
    branch = body.default_branch or info["default_branch"]
    repo = session.scalar(select(m.Repository).where(m.Repository.full_name == full_name))
    _check_project_free(session, body.jira_project_key, repo.id if repo else None)
    if repo is None:
        repo = m.Repository(full_name=full_name)
        session.add(repo)
    repo.default_branch = branch
    repo.jira_project_key = body.jira_project_key
    repo.review_status = body.review_status
    repo.config_yaml = _checked_config(body.config_yaml)
    repo.active = True
    audit(session, "repository.add", full_name)
    session.commit()
    has_file = github.has_file(full_name, "autopilot.yaml", branch)
    return views.repository(repo) | {"has_config_file": has_file}


@router.patch("/repositories/{repository_id}")
def edit_repository(repository_id: int, body: RepositoryEdit, session: Db) -> dict[str, Any]:
    repo = _repository(session, repository_id)
    changes = body.model_dump(exclude_unset=True)
    if key := changes.get("jira_project_key"):
        _check_project_free(session, key, repo.id)
    if "config_yaml" in changes:
        repo.config_yaml = _checked_config(changes.pop("config_yaml"))
    for name, value in changes.items():
        if value is not None:
            setattr(repo, name, value)
    audit(session, "repository.edit", repo.full_name)
    session.commit()
    return views.repository(repo)


@router.delete("/repositories/{repository_id}")
def remove_repository(repository_id: int, session: Db) -> dict[str, bool]:
    repo = _repository(session, repository_id)
    active = session.scalar(
        select(m.Run.id)
        .join(m.Task)
        .where(m.Task.repository_id == repo.id, m.Run.status.not_in(m.TERMINAL))
        .limit(1)
    )
    if active:
        raise ServiceError(409, "cancel this repository's active runs first")
    repo.active = False  # history stays
    audit(session, "repository.remove", repo.full_name)
    session.commit()
    return {"ok": True}


# tasks


@router.get("/tasks")
def tasks(session: Db) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.Task)
        .join(m.Repository)
        .where(m.Repository.active)
        .order_by(m.Task.synced_at.desc(), m.Task.id.desc())
    )
    return [views.task(session, row) for row in rows]


@router.post("/tasks/sync")
def sync(session: Db, vault: Secrets) -> dict[str, int]:
    return {"synced": services.sync_tasks(session, vault)}


@router.get("/tasks/{key}")
def task(key: str, session: Db) -> dict[str, Any]:
    row = session.scalar(select(m.Task).where(m.Task.jira_key == key.upper()))
    if row is None:
        raise ServiceError(404, f"{key} has not been synced")
    return views.task(session, row) | {"description": row.description}


# runs


class RunStart(BaseModel):
    task_key: str
    require_plan_approval: bool = True


class Answer(BaseModel):
    content_hash: str
    comment: str = Field(default="", max_length=10_000)


@router.get("/runs")
def runs(session: Db, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[dict[str, Any]]:
    rows = session.scalars(select(m.Run).order_by(m.Run.id.desc()).limit(limit))
    return [views.run(row) for row in rows]


@router.post("/runs", status_code=201)
def start_run(
    body: RunStart,
    session: Db,
    vault: Secrets,
    idempotency_key: Annotated[str | None, Header(max_length=200)] = None,
) -> dict[str, Any]:
    run = services.create_run(
        session,
        vault,
        body.task_key,
        require_plan_approval=body.require_plan_approval,
        idempotency_key=idempotency_key,
    )
    return views.run(run)


@router.get("/runs/{run_id}")
def run_detail(run_id: str, session: Db) -> dict[str, Any]:
    return views.run_detail(session, services.get_run(session, run_id))


@router.get("/runs/{run_id}/events")
def run_events(run_id: str, session: Db, after: int = 0) -> list[dict[str, Any]]:
    return views.events(session, services.get_run(session, run_id).id, after)


@router.get("/runs/{run_id}/stream")
def run_stream(
    run_id: str,
    request: Request,
    session: Db,
    last_event_id: Annotated[int | None, Header()] = None,
) -> StreamingResponse:
    """Server-sent events until the run finishes."""
    number = services.get_run(session, run_id).id
    sessions = request.app.state.db.sessions

    def read(after: int) -> tuple[list[dict[str, Any]], str]:
        with sessions() as db:
            status = db.get_one(m.Run, number).status
            return views.events(db, number, after), status

    async def stream() -> AsyncIterator[str]:
        after = last_event_id or 0
        previous = ""
        while not await request.is_disconnected():
            events, status = await run_in_threadpool(read, after)
            for event in events:
                after = event["seq"]
                yield f"id: {after}\nevent: log\ndata: {views.dumps(event)}\n\n"
            if status != previous:
                previous = status
                yield f"event: status\ndata: {views.dumps({'status': status})}\n\n"
            if RunStatus(status).is_terminal:
                yield "event: end\ndata: {}\n\n"
                return
            await asyncio.sleep(1)
            yield ": keep-alive\n\n"

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.post("/runs/{run_id}/approve")
def approve(run_id: str, body: Answer, session: Db) -> dict[str, Any]:
    return views.run(services.decide(session, run_id, "approve", body.content_hash, body.comment))


@router.post("/runs/{run_id}/reject")
def reject(run_id: str, body: Answer, session: Db) -> dict[str, Any]:
    return views.run(services.decide(session, run_id, "reject", body.content_hash, body.comment))


@router.post("/runs/{run_id}/revise")
def revise(run_id: str, body: Answer, session: Db) -> dict[str, Any]:
    return views.run(services.decide(session, run_id, "revise", body.content_hash, body.comment))


@router.post("/runs/{run_id}/cancel")
def cancel(run_id: str, session: Db) -> dict[str, Any]:
    return views.run(services.cancel(session, run_id))


@router.post("/runs/{run_id}/retry", status_code=201)
def retry(run_id: str, session: Db, vault: Secrets) -> dict[str, Any]:
    return views.run(services.retry(session, vault, run_id))


@router.get("/pull-requests")
def pull_requests(session: Db) -> list[dict[str, Any]]:
    rows = session.scalars(select(m.Run).where(m.Run.pr_url.is_not(None)).order_by(m.Run.id.desc()))
    return [views.run(row) for row in rows]


# runners and the kill switch


class RunnerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


@router.get("/runners")
def runners(session: Db) -> list[dict[str, Any]]:
    rows = session.scalars(select(m.Runner).where(~m.Runner.revoked).order_by(m.Runner.id))
    return [
        {
            "id": row.id,
            "name": row.name,
            "online": bool(row.last_seen_at and m.now() - row.last_seen_at < _ONLINE),
            "last_seen_at": row.last_seen_at,
            "providers": row.capabilities.get("providers", []),
        }
        for row in rows
    ]


@router.post("/runners", status_code=201)
def register_runner(body: RunnerCreate, session: Db) -> dict[str, Any]:
    value = new_token()
    runner = m.Runner(name=body.name, token_hash=hash_token(value))
    session.add(runner)
    audit(session, "runner.register", body.name)
    try:
        session.commit()
    except IntegrityError as exc:
        raise ServiceError(409, "could not register the runner") from exc
    return {"id": runner.id, "name": runner.name, "token": value}


@router.delete("/runners/{runner_id}")
def revoke_runner(runner_id: int, session: Db) -> dict[str, bool]:
    runner = session.get(m.Runner, runner_id)
    if runner is None:
        raise ServiceError(404, "no such runner")
    runner.revoked = True
    audit(session, "runner.revoke", runner.name)
    session.commit()
    return {"ok": True}


class Pause(BaseModel):
    paused: bool


@router.put("/control")
def control(body: Pause, session: Db) -> dict[str, bool]:
    """While paused, no runner is given new work."""
    session.scalars(select(m.User)).one().paused = body.paused
    audit(session, "control.pause" if body.paused else "control.resume", "all")
    session.commit()
    return {"paused": body.paused}
