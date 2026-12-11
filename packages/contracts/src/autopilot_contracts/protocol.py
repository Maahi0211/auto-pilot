"""Messages between the API and a runner (ARCHITECTURE.md section 10)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from autopilot_contracts.agents import ProviderStatus
from autopilot_contracts.events import EventEnvelope

Outcome = Literal[
    "pr_created",
    "awaiting_approval",
    "needs_clarification",
    "rejected",
    "failed",
    "parked",
    "cancelled",
]

LEASE_SECONDS = 60
MAX_ARTIFACT_CHARS = 400_000


class _Message(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JobDecision(_Message):
    decision: Literal["approve", "revise"]
    content_hash: str
    comment: str = ""


class RunnerJob(_Message):
    job_id: int
    epoch: int  # which delivery of the job this is; stale ones are refused
    run_id: str  # shown to people, e.g. RUN-7
    run_key: str  # unique, used for the local workspace
    task_key: str
    title: str
    description: str
    repository: str
    clone_url: str
    api_url: str  # GitHub REST base
    base_branch: str
    branch_slug: str
    require_plan_approval: bool
    fallback_config: str | None = None
    decision: JobDecision | None = None


class RunnerHeartbeat(_Message):
    providers: list[ProviderStatus] = Field(default_factory=list)


class LeaseRef(_Message):
    epoch: int


class LeaseStatus(_Message):
    cancel: bool = False


class EventBatch(_Message):
    epoch: int
    events: list[EventEnvelope] = Field(max_length=500)


class PullRequestResult(_Message):
    number: int
    url: str


class JobCompletion(_Message):
    epoch: int
    outcome: Outcome
    detail: str = ""
    approval: dict[str, Any] | None = None
    pull_request: PullRequestResult | None = None
    artifacts: dict[str, str] = Field(default_factory=dict)


class GitCredentials(_Message):
    token: str
