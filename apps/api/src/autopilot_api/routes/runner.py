"""The runner protocol. A runner token can do these things and nothing else."""

from autopilot_contracts.protocol import (
    EventBatch,
    GitCredentials,
    JobCompletion,
    LeaseRef,
    LeaseStatus,
    RunnerHeartbeat,
    RunnerJob,
)
from fastapi import APIRouter, Response

from autopilot_api import models as m
from autopilot_api import services
from autopilot_api.routes.deps import Config, CurrentRunner, Db, Secrets

router = APIRouter(prefix="/runner", tags=["runner"])


@router.post("/heartbeat")
def heartbeat(body: RunnerHeartbeat, runner: CurrentRunner, session: Db) -> LeaseStatus:
    runner.last_seen_at = m.now()
    runner.capabilities = {"providers": [p.model_dump(mode="json") for p in body.providers]}
    session.commit()
    return LeaseStatus()


@router.post("/claim", response_model=RunnerJob | None)
def claim(runner: CurrentRunner, session: Db, settings: Config) -> RunnerJob | Response:
    runner.last_seen_at = m.now()
    session.commit()
    return services.claim(session, runner, settings) or Response(status_code=204)


@router.post("/jobs/{job_id}/heartbeat")
def job_heartbeat(job_id: int, body: LeaseRef, runner: CurrentRunner, session: Db) -> LeaseStatus:
    runner.last_seen_at = m.now()
    job = services.leased_job(session, runner, job_id, body.epoch)
    return LeaseStatus(cancel=services.renew(session, job))


@router.post("/jobs/{job_id}/events")
def events(job_id: int, body: EventBatch, runner: CurrentRunner, session: Db) -> LeaseStatus:
    job = services.leased_job(session, runner, job_id, body.epoch)
    services.add_events(session, job, body.events)
    return LeaseStatus()


@router.post("/jobs/{job_id}/credentials")
def credentials(
    job_id: int, body: LeaseRef, runner: CurrentRunner, session: Db, vault: Secrets
) -> GitCredentials:
    """The GitHub token, only while the runner holds a job."""
    services.leased_job(session, runner, job_id, body.epoch)
    return GitCredentials(token=services.github_token(session, vault))


@router.post("/jobs/{job_id}/complete")
def complete(job_id: int, body: JobCompletion, runner: CurrentRunner, session: Db) -> LeaseStatus:
    job = services.leased_job(session, runner, job_id, body.epoch)
    services.complete(session, job, body)
    return LeaseStatus()
