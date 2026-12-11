"""Claim jobs from the API and run them here, where the coding agent is signed in.

Only this process talks to the coding agent. The API never sees its credentials.
The GitHub token is fetched per job, held in memory and never written to disk.

If the runner is stopped mid-job it reports nothing: the lease expires, the job is
queued again and the run continues from its last checkpoint.
"""

import logging
import threading
from collections.abc import Callable, Mapping
from pathlib import Path

from autopilot_client import ApiClient, ApiError, Unreachable
from autopilot_contracts.events import EventEnvelope
from autopilot_contracts.protocol import (
    MAX_ARTIFACT_CHARS,
    EventBatch,
    JobCompletion,
    LeaseRef,
    LeaseStatus,
    PullRequestResult,
    RunnerHeartbeat,
    RunnerJob,
)
from autopilot_engine.events import EventLog
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import CodingAgentProvider
from autopilot_engine.publisher import PublishError, PublishRequest, git_auth_env, publish
from autopilot_engine.redaction import redact
from autopilot_engine.validation import Validator
from autopilot_engine.workflow.runner import (
    Decision,
    ImplementationRunner,
    Result,
    ValidatorFactory,
)

log = logging.getLogger("autopilot.runner")

_BATCH = 200


class _Job:
    """Keeps one job's lease alive and streams its events while the engine works."""

    def __init__(self, client: ApiClient, job: RunnerJob, run_dir: Path, interval: float) -> None:
        self.client = client
        self.job = job
        self.events_path = run_dir / "events.jsonl"
        self.cancel = CancelToken()
        self.lease_lost = False
        self._sent = 0
        self._done = threading.Event()
        self._upload_lock = threading.Lock()
        self._thread = threading.Thread(target=self._loop, args=(interval,), daemon=True)

    def __enter__(self) -> "_Job":
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._done.set()
        self._thread.join(timeout=30)

    def _loop(self, interval: float) -> None:
        while not self._done.wait(interval):
            try:
                self.beat()
                self.upload()
            except Unreachable as exc:
                log.warning("%s", exc)
            except ApiError as exc:
                if exc.status == 409:  # someone else owns the job now
                    self.lease_lost = True
                    self.cancel.cancel()
                    return
                log.warning("API refused an update: %s", exc)

    def beat(self) -> None:
        body = LeaseRef(epoch=self.job.epoch).model_dump()
        reply = self.client.post(f"/runner/jobs/{self.job.job_id}/heartbeat", body)
        if LeaseStatus.model_validate(reply).cancel:
            self.cancel.cancel()

    def upload(self) -> None:
        """Send events not yet acknowledged. The server ignores ones it already has."""
        with self._upload_lock:
            if not self.events_path.exists():
                return
            # Read only: EventLog would "repair" a line the engine is still writing.
            data = self.events_path.read_bytes()
            complete = data[: data.rfind(b"\n") + 1].splitlines()
            events = [EventEnvelope.model_validate_json(line) for line in complete if line]
            pending = [event for event in events if event.seq > self._sent]
            for start in range(0, len(pending), _BATCH):
                batch = EventBatch(epoch=self.job.epoch, events=pending[start : start + _BATCH])
                self.client.post(
                    f"/runner/jobs/{self.job.job_id}/events", batch.model_dump(mode="json")
                )
                self._sent = batch.events[-1].seq


class Daemon:
    def __init__(
        self,
        client: ApiClient,
        home: Path,
        providers: Mapping[str, CodingAgentProvider],
        validator_factory: ValidatorFactory = Validator,
        *,
        poll_seconds: float = 2,
        lease_beat_seconds: float = 5,
    ) -> None:
        self.client = client
        self.home = home
        self.providers = providers
        self.validator_factory = validator_factory
        self.poll_seconds = poll_seconds
        self.lease_beat_seconds = lease_beat_seconds
        self.stopping = threading.Event()
        self._current: _Job | None = None

    def stop(self) -> None:
        self.stopping.set()
        if self._current:
            self._current.cancel.cancel()

    def heartbeat(self) -> None:
        statuses = [provider.probe() for provider in self.providers.values()]
        self.client.post(
            "/runner/heartbeat", RunnerHeartbeat(providers=statuses).model_dump(mode="json")
        )

    def run_forever(self, on_job: Callable[[RunnerJob], None] | None = None) -> None:
        def keep_alive() -> None:
            while not self.stopping.is_set():
                try:
                    self.heartbeat()
                except (Unreachable, ApiError) as exc:
                    log.warning("%s", exc)
                self.stopping.wait(15)

        threading.Thread(target=keep_alive, daemon=True).start()
        while not self.stopping.is_set():
            try:
                job = self.claim()
            except Unreachable as exc:
                log.warning("%s", exc)
                self.stopping.wait(self.poll_seconds * 3)
                continue
            if job is None:
                self.stopping.wait(self.poll_seconds)
                continue
            if on_job:
                on_job(job)
            try:
                self.handle(job)
            except (Unreachable, ApiError) as exc:
                log.error("could not report %s: %s", job.run_id, exc)

    def claim(self) -> RunnerJob | None:
        reply = self.client.post("/runner/claim")
        return None if reply is None else RunnerJob.model_validate(reply)

    def run_once(self) -> RunnerJob | None:
        """Claim and run at most one job."""
        job = self.claim()
        if job:
            self.handle(job)
        return job

    def handle(self, job: RunnerJob) -> None:
        run_dir = self.home / "runs" / job.run_key
        with _Job(self.client, job, run_dir, self.lease_beat_seconds) as active:
            self._current = active
            try:
                completion = self._run(active)
            except Exception as exc:  # a job must always end with an answer
                log.exception("run %s failed", job.run_id)
                completion = JobCompletion(
                    epoch=job.epoch, outcome="failed", detail=redact(str(exc))[:2000]
                )
            finally:
                self._current = None

        if self.stopping.is_set() or active.lease_lost:
            return
        completion.artifacts = self._artifacts(run_dir)
        active.upload()
        self._report(job, completion)

    def _report(self, job: RunnerJob, completion: JobCompletion) -> None:
        body = completion.model_dump(mode="json")
        for attempt in range(5):
            try:
                self.client.post(f"/runner/jobs/{job.job_id}/complete", body)
                return
            except Unreachable:
                if attempt == 4:
                    raise
                self.stopping.wait(2**attempt)

    def _token(self, job: RunnerJob) -> str:
        body = LeaseRef(epoch=job.epoch).model_dump()
        return str(self.client.post(f"/runner/jobs/{job.job_id}/credentials", body)["token"])

    def _run(self, active: _Job) -> JobCompletion:
        job = active.job
        runner = ImplementationRunner(
            self.home,
            self.providers,
            self.validator_factory,
            require_plan_approval=job.require_plan_approval,
            cancel=active.cancel,
            fallback_config=job.fallback_config,
        )
        token = self._token(job)
        decision = None
        if job.decision:
            decision = Decision(
                job.decision.decision, job.decision.content_hash, job.decision.comment
            )
        result = runner.execute(
            job.run_key,
            job.clone_url,
            job.title,
            job.description,
            base_ref=job.base_branch,
            git_env=git_auth_env(job.clone_url, token),
            decision=decision,
        )
        if result.outcome != "ready_to_publish":
            return JobCompletion.model_validate(
                {
                    "epoch": job.epoch,
                    "outcome": result.outcome,
                    "detail": result.detail,
                    "approval": result.approval,
                }
            )
        active.beat()  # last chance to see a cancellation before anything leaves
        if active.cancel.cancelled:
            return JobCompletion(epoch=job.epoch, outcome="cancelled")
        return self._publish(runner, job, result)

    def _publish(
        self, runner: ImplementationRunner, job: RunnerJob, result: Result
    ) -> JobCompletion:
        assert result.tree
        workspace = runner.workspace(job.run_key)
        config = runner.config(workspace)
        title = f"{job.task_key}: {job.title}"[:200]
        request = PublishRequest(
            remote_url=job.clone_url,
            api_url=job.api_url,
            repository=job.repository,
            branch=f"{config.pull_request.branch_prefix}{job.branch_slug}",
            base_branch=job.base_branch,
            title=title,
            body=_body(job, result),
            draft=config.pull_request.draft,
        )
        events = EventLog(job.run_key, workspace.run_dir / "events.jsonl")
        events.emit("step", {"node": "publish"})
        try:
            ref = publish(
                workspace,
                result.tree,
                request,
                self._token(job),
                config.security.protected_paths,
            )
        except PublishError as exc:
            events.emit("outcome", {"outcome": "failed", "detail": str(exc)})
            return JobCompletion(epoch=job.epoch, outcome="failed", detail=redact(str(exc)))
        events.emit("pull_request", {"number": ref.number, "url": ref.url})
        return JobCompletion(
            epoch=job.epoch,
            outcome="pr_created",
            pull_request=PullRequestResult(number=ref.number, url=ref.url),
        )

    @staticmethod
    def _artifacts(run_dir: Path) -> dict[str, str]:
        directory = run_dir / "artifacts"
        if not directory.is_dir():
            return {}
        return {
            path.name: redact(path.read_text(encoding="utf-8", errors="replace"))[
                :MAX_ARTIFACT_CHARS
            ]
            for path in sorted(directory.iterdir())
            if path.is_file()
        }


def _body(job: RunnerJob, result: Result) -> str:
    # Only text Auto-Pilot controls: no ticket or agent prose, which could mention people.
    return (
        f"Prepared by Auto-Pilot for **{job.task_key}** ({job.run_id}).\n\n"
        "The repository's validation commands passed in an isolated container and an "
        "automated review found nothing blocking. Neither replaces a human review.\n\n"
        "Nothing is merged automatically."
    )
