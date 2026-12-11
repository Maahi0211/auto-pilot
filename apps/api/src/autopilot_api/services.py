"""Rules of the control plane. Routes and background loops call these."""

import logging
import uuid
from datetime import timedelta
from typing import Any

from autopilot_contracts.events import EventEnvelope
from autopilot_contracts.protocol import LEASE_SECONDS, JobCompletion, JobDecision, RunnerJob
from autopilot_contracts.states import (
    RunStatus,
    TaskState,
    transition_run,
    transition_task,
)
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from autopilot_api import models as m
from autopilot_api.github import GitHub, GitHubError
from autopilot_api.jira import ISSUE_KEY, Issue, Jira, JiraError
from autopilot_api.security import Vault
from autopilot_api.settings import Settings

log = logging.getLogger("autopilot.api")

PARK_MINUTES = 30
MAX_DELIVERIES = 3
MAX_OUTBOX_ATTEMPTS = 8


class ServiceError(RuntimeError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def audit(session: Session, action: str, subject: str) -> None:
    session.add(m.AuditLog(action=action, subject=subject))


# integrations


def jira_client(session: Session, vault: Vault) -> Jira:
    row = session.get(m.Integration, "jira")
    if row is None:
        raise ServiceError(409, "Jira is not connected")
    return Jira(row.config["site_url"], row.config["email"], vault.open(row.secret))


def github_token(session: Session, vault: Vault) -> str:
    row = session.get(m.Integration, "github")
    if row is None:
        raise ServiceError(409, "GitHub is not connected")
    return vault.open(row.secret)


def github_client(session: Session, vault: Vault, settings: Settings) -> GitHub:
    return GitHub(settings.github_api, github_token(session, vault))


# state


def _set_run(run: m.Run, status: RunStatus) -> None:
    if run.status != status:
        run.status = transition_run(RunStatus(run.status), status).value


def _set_task(task: m.Task, state: TaskState) -> None:
    if task.state != state:
        task.state = transition_task(TaskState(task.state), state).value


def _finish(session: Session, run: m.Run, status: RunStatus, detail: str = "") -> None:
    _set_run(run, status)
    run.detail = detail
    target = {
        RunStatus.PR_CREATED: TaskState.IN_REVIEW,
        RunStatus.NEEDS_CLARIFICATION: TaskState.BLOCKED,
    }.get(status, TaskState.READY)
    _set_task(run.task, target)
    for job in session.scalars(select(m.Job).where(m.Job.run_id == run.id, m.Job.status != "done")):
        job.status = "done"


def _enqueue(session: Session, run: m.Run, decision: dict[str, Any] | None = None) -> None:
    session.add(m.Job(run_id=run.id, decision=decision))


# tasks


def _upsert_task(session: Session, jira: Jira, repo: m.Repository, issue: Issue) -> m.Task:
    task = session.scalar(select(m.Task).where(m.Task.jira_key == issue.key))
    if task is None:
        task = m.Task(jira_key=issue.key, state=TaskState.READY.value)
        session.add(task)
    task.repository = repo
    task.title = issue.title
    task.description = issue.description
    task.jira_status = issue.status
    task.priority = issue.priority
    task.assignee = issue.assignee
    task.url = f"{jira.site_url}/browse/{issue.key}"
    task.synced_at = m.now()
    return task


def _repositories_by_project(session: Session) -> dict[str, m.Repository]:
    rows = session.scalars(select(m.Repository).where(m.Repository.active))
    return {repo.jira_project_key: repo for repo in rows}


def sync_tasks(session: Session, vault: Vault) -> int:
    jira = jira_client(session, vault)
    repos = _repositories_by_project(session)
    issues = jira.open_issues(sorted(repos))
    for issue in issues:
        if issue.project in repos:
            _upsert_task(session, jira, repos[issue.project], issue)
    session.flush()
    # Drop tasks Jira no longer lists as open, unless there is history to keep.
    seen = {issue.key for issue in issues}
    idle = (TaskState.READY.value, TaskState.BLOCKED.value)
    for task in session.scalars(select(m.Task).where(m.Task.state.in_(idle))):
        has_runs = session.scalar(select(m.Run.id).where(m.Run.task_id == task.id).limit(1))
        if task.jira_key not in seen and not has_runs:
            session.delete(task)
    session.commit()
    return len(issues)


# runs


def create_run(
    session: Session,
    vault: Vault,
    task_key: str,
    *,
    require_plan_approval: bool = True,
    idempotency_key: str | None = None,
    retry_of: int | None = None,
) -> m.Run:
    task_key = task_key.strip().upper()
    if not ISSUE_KEY.fullmatch(task_key):
        raise ServiceError(422, f"not a Jira issue key: {task_key}")
    if idempotency_key and (seen := session.get(m.IdempotencyKey, idempotency_key)):
        if seen.task_key != task_key:
            raise ServiceError(409, "this idempotency key was used for another task")
        return session.get_one(m.Run, seen.run_id)

    # Always read the ticket again, so the run works from what it says now.
    jira = jira_client(session, vault)
    issue = jira.issue(task_key)
    repo = _repositories_by_project(session).get(issue.project)
    if repo is None:
        raise ServiceError(409, f"no repository is mapped to Jira project {issue.project}")
    task = _upsert_task(session, jira, repo, issue)
    try:
        session.flush()
    except IntegrityError as exc:  # another request added the same issue just now
        session.rollback()
        raise ServiceError(409, f"{task_key} is being started already") from exc

    if task.state == TaskState.IN_REVIEW:
        raise ServiceError(409, f"{task_key} already has an open pull request")
    if task.state == TaskState.DONE:
        raise ServiceError(409, f"{task_key} was already merged")
    if task.state == TaskState.ACTIVE:
        raise ServiceError(409, f"{task_key} already has an active run")
    if task.state in (TaskState.BLOCKED, TaskState.DISCOVERED):
        _set_task(task, TaskState.READY)
    _set_task(task, TaskState.ACTIVE)

    run = m.Run(
        key=uuid.uuid4().hex,
        task=task,
        title=issue.title,
        description=issue.description,
        require_plan_approval=require_plan_approval,
        retry_of=retry_of,
    )
    session.add(run)
    try:
        session.flush()
        _enqueue(session, run)
        if idempotency_key:
            session.add(m.IdempotencyKey(key=idempotency_key, run_id=run.id, task_key=task_key))
        audit(session, "run.create", f"{run.public_id} {task_key}")
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ServiceError(409, f"{task_key} already has an active run") from exc
    return run


def get_run(session: Session, run_id: str, lock: bool = False) -> m.Run:
    number = run_id.upper().removeprefix("RUN-")
    run = session.get(m.Run, int(number), with_for_update=lock) if number.isdigit() else None
    if run is None:
        raise ServiceError(404, f"no run called {run_id}")
    return run


def pending_approval(session: Session, run: m.Run) -> m.Approval | None:
    return session.scalar(
        select(m.Approval).where(m.Approval.run_id == run.id, m.Approval.status == "pending")
    )


def decide(
    session: Session, run_id: str, action: str, content_hash: str, comment: str = ""
) -> m.Run:
    run = get_run(session, run_id, lock=True)
    approval = pending_approval(session, run)
    if run.status != RunStatus.AWAITING_APPROVAL or approval is None:
        raise ServiceError(409, f"{run.public_id} is not waiting for approval")
    if approval.content_hash != content_hash:
        raise ServiceError(409, "the content changed since you looked at it; read it again")
    if action == "revise" and not comment.strip():
        raise ServiceError(422, "say what should change")
    approval.status = {"approve": "approved", "reject": "rejected", "revise": "revised"}[action]
    approval.comment = comment
    approval.decided_at = m.now()
    if action == "reject":
        _finish(session, run, RunStatus.REJECTED, comment)
    else:
        _set_run(run, RunStatus.QUEUED)
        decision = JobDecision.model_validate(
            {"decision": action, "content_hash": content_hash, "comment": comment}
        )
        _enqueue(session, run, decision.model_dump())
    audit(session, f"run.{action}", run.public_id)
    session.commit()
    return run


def cancel(session: Session, run_id: str) -> m.Run:
    run = get_run(session, run_id, lock=True)
    if RunStatus(run.status).is_terminal:
        raise ServiceError(409, f"{run.public_id} has already finished")
    run.cancel_requested = True
    if run.status != RunStatus.RUNNING:
        _finish(session, run, RunStatus.CANCELLED)
    audit(session, "run.cancel", run.public_id)
    session.commit()
    return run


def retry(session: Session, vault: Vault, run_id: str) -> m.Run:
    previous = get_run(session, run_id)
    if not RunStatus(previous.status).is_terminal:
        raise ServiceError(409, f"{previous.public_id} is still active")
    return create_run(
        session,
        vault,
        previous.task.jira_key,
        require_plan_approval=previous.require_plan_approval,
        retry_of=previous.id,
    )


# runner protocol


def claim(session: Session, runner: m.Runner, settings: Settings) -> RunnerJob | None:
    owner = session.scalar(select(m.User).limit(1))
    if owner is None or owner.paused:
        return None
    job = session.scalar(
        select(m.Job)
        .join(m.Run)
        .where(
            m.Job.status == "pending",
            # A run's workspace is on the runner that started it.
            (m.Run.runner_id.is_(None)) | (m.Run.runner_id == runner.id),
        )
        .order_by(m.Job.id)
        .limit(1)
        .with_for_update(skip_locked=True, of=m.Job)
    )
    if job is None:
        return None
    run = job.run
    job.status = "leased"
    job.epoch += 1
    job.runner_id = runner.id
    job.lease_expires_at = m.now() + timedelta(seconds=LEASE_SECONDS)
    run.runner_id = runner.id
    _set_run(run, RunStatus.RUNNING)
    repo = run.task.repository
    payload = RunnerJob(
        job_id=job.id,
        epoch=job.epoch,
        run_id=run.public_id,
        run_key=run.key,
        task_key=run.task.jira_key,
        title=run.title,
        description=run.description,
        repository=repo.full_name,
        clone_url=f"{settings.git_base}/{repo.full_name}.git",
        api_url=settings.github_api,
        base_branch=repo.default_branch,
        branch_slug=f"{run.task.jira_key.lower()}-{run.id}",
        require_plan_approval=run.require_plan_approval,
        fallback_config=repo.config_yaml,
        decision=JobDecision.model_validate(job.decision) if job.decision else None,
    )
    session.commit()
    return payload


def leased_job(session: Session, runner: m.Runner, job_id: int, epoch: int) -> m.Job:
    job = session.get(m.Job, job_id, with_for_update=True)
    if job is None or job.status != "leased" or job.epoch != epoch or job.runner_id != runner.id:
        raise ServiceError(409, "this runner no longer holds the job")
    return job


def renew(session: Session, job: m.Job) -> bool:
    job.lease_expires_at = m.now() + timedelta(seconds=LEASE_SECONDS)
    cancel_requested = job.run.cancel_requested
    session.commit()
    return cancel_requested


def add_events(session: Session, job: m.Job, events: list[EventEnvelope]) -> None:
    for event in events:
        session.execute(
            insert(m.Event)
            .values(
                run_id=job.run_id,
                seq=event.seq,
                type=event.type,
                payload=event.payload,
                at=event.at,
            )
            .on_conflict_do_nothing()
        )
        if event.type == "step":
            job.run.step = str(event.payload.get("node", ""))
    session.commit()


def complete(session: Session, job: m.Job, completion: JobCompletion) -> None:
    run = job.run
    for name, content in completion.artifacts.items():
        session.merge(m.Artifact(run_id=run.id, name=name[:200], content=content))
    job.status = "done"
    outcome = completion.outcome

    if run.cancel_requested and outcome != "pr_created":
        _finish(session, run, RunStatus.CANCELLED)
    elif outcome == "pr_created":
        if completion.pull_request is None:
            raise ServiceError(422, "a pull request result is required")
        run.pr_number = completion.pull_request.number
        run.pr_url = completion.pull_request.url
        run.pr_state = "open"
        _finish(session, run, RunStatus.PR_CREATED)
        _announce(session, run)
    elif outcome == "awaiting_approval":
        _request_approval(session, run, completion.approval or {})
        _set_run(run, RunStatus.AWAITING_APPROVAL)
    elif outcome == "parked":
        _set_run(run, RunStatus.PARKED)
        run.detail = completion.detail
        run.parked_until = m.now() + timedelta(minutes=PARK_MINUTES)
    else:
        status = RunStatus.FAILED if outcome == "rejected" else RunStatus(outcome)
        _finish(session, run, status, completion.detail)
    session.commit()


def _request_approval(session: Session, run: m.Run, request: dict[str, Any]) -> None:
    kind, content_hash = request.get("kind"), request.get("hash")
    if kind not in ("plan", "diff") or not isinstance(content_hash, str):
        raise ServiceError(422, "malformed approval request")
    content = str(request.get("plan") or "\n".join(request.get("reasons", [])))
    approval = session.scalar(
        select(m.Approval).where(
            m.Approval.run_id == run.id,
            m.Approval.kind == kind,
            m.Approval.content_hash == content_hash,
        )
    )
    if approval is None:
        approval = m.Approval(run_id=run.id, kind=kind, content_hash=content_hash)
        session.add(approval)
    approval.content = content
    approval.status = "pending"


def _announce(session: Session, run: m.Run) -> None:
    key = run.task.jira_key
    session.add(
        m.Outbox(
            dedupe_key=f"comment:{run.id}",
            kind="jira_comment",
            payload={
                "key": key,
                "text": f"Auto-Pilot opened a draft pull request for review: {run.pr_url}",
                "marker": f"[auto-pilot {run.public_id}]",
            },
        )
    )
    session.add(
        m.Outbox(
            dedupe_key=f"transition:{run.id}",
            kind="jira_transition",
            payload={"key": key, "status": run.task.repository.review_status},
        )
    )


# background work


def reap(session: Session) -> None:
    """Requeue or fail jobs whose runner stopped renewing them."""
    expired = session.scalars(
        select(m.Job)
        .where(m.Job.status == "leased", m.Job.lease_expires_at < m.now())
        .with_for_update(skip_locked=True)
    ).all()
    for job in expired:
        run = job.run
        if run.cancel_requested:
            _finish(session, run, RunStatus.CANCELLED)
        elif job.epoch >= MAX_DELIVERIES:
            _finish(session, run, RunStatus.FAILED, "the runner stopped responding repeatedly")
        else:
            job.status = "pending"
            _set_run(run, RunStatus.QUEUED)
    parked = select(m.Run).where(
        m.Run.status == RunStatus.PARKED.value, m.Run.parked_until < m.now()
    )
    for run in session.scalars(parked.with_for_update(skip_locked=True)).all():
        _set_run(run, RunStatus.QUEUED)
        _enqueue(session, run)
    session.commit()


def send_outbox(session: Session, vault: Vault) -> None:
    due = session.scalars(
        select(m.Outbox)
        .where(
            m.Outbox.sent_at.is_(None),
            m.Outbox.attempts < MAX_OUTBOX_ATTEMPTS,
            m.Outbox.available_at <= m.now(),
        )
        .order_by(m.Outbox.id)
        .with_for_update(skip_locked=True)
    ).all()
    for message in due:
        try:
            jira = jira_client(session, vault)
            data = message.payload
            if message.kind == "jira_comment":
                jira.comment_once(data["key"], data["marker"], data["text"])
            else:
                jira.move_to(data["key"], data["status"])
        except (JiraError, ServiceError, ValueError) as exc:
            message.attempts += 1
            message.error = str(exc)
            message.available_at = m.now() + timedelta(seconds=10 * 2**message.attempts)
            log.warning("Jira update for %s failed: %s", message.payload.get("key"), exc)
        else:
            message.sent_at = m.now()
            message.error = ""
    session.commit()


def poll_pull_requests(session: Session, vault: Vault, settings: Settings) -> None:
    runs = session.scalars(select(m.Run).where(m.Run.pr_state == "open")).all()
    if not runs:
        return
    github = github_client(session, vault, settings)
    for run in runs:
        try:
            state = github.pull_state(run.task.repository.full_name, run.pr_number or 0)
        except GitHubError as exc:
            log.warning("could not check %s: %s", run.pr_url, exc)
            continue
        if state == "open":
            continue
        run.pr_state = state
        if run.task.state == TaskState.IN_REVIEW:
            _set_task(run.task, TaskState.DONE if state == "merged" else TaskState.READY)
    session.commit()
