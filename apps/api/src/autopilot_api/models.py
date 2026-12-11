"""Database tables. One installation has one owner (ADR-0004)."""

from datetime import UTC, datetime
from typing import Any

from autopilot_contracts.states import RunStatus
from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

TERMINAL = tuple(status.value for status in RunStatus if status.is_terminal)


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {  # noqa: RUF012
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSON,
    }


class User(Base):
    __tablename__ = "user"
    id: Mapped[int] = mapped_column(primary_key=True)
    password_hash: Mapped[str]
    paused: Mapped[bool] = mapped_column(default=False)  # kill switch
    created_at: Mapped[datetime] = mapped_column(default=now)


class Token(Base):
    __tablename__ = "token"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str]  # session or cli
    expires_at: Mapped[datetime]


class Integration(Base):
    __tablename__ = "integration"
    kind: Mapped[str] = mapped_column(primary_key=True)  # jira or github
    config: Mapped[dict[str, Any]]  # nothing secret
    secret: Mapped[str] = mapped_column(Text)  # encrypted
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class Repository(Base):
    __tablename__ = "repository"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(unique=True)
    default_branch: Mapped[str]
    jira_project_key: Mapped[str]
    review_status: Mapped[str] = mapped_column(default="In Review")
    config_yaml: Mapped[str | None] = mapped_column(Text)  # used if the repo has none
    active: Mapped[bool] = mapped_column(default=True)


class Task(Base):
    __tablename__ = "task"
    id: Mapped[int] = mapped_column(primary_key=True)
    jira_key: Mapped[str] = mapped_column(unique=True)
    repository_id: Mapped[int] = mapped_column(ForeignKey("repository.id"))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, default="")
    jira_status: Mapped[str] = mapped_column(default="")
    priority: Mapped[str] = mapped_column(default="")
    assignee: Mapped[str] = mapped_column(default="")
    url: Mapped[str] = mapped_column(default="")
    state: Mapped[str] = mapped_column(default="ready")
    synced_at: Mapped[datetime] = mapped_column(default=now)
    repository: Mapped[Repository] = relationship()


class Runner(Base):
    __tablename__ = "runner"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    token_hash: Mapped[str] = mapped_column(unique=True)
    capabilities: Mapped[dict[str, Any]] = mapped_column(default=dict)
    last_seen_at: Mapped[datetime | None]
    revoked: Mapped[bool] = mapped_column(default=False)


class Run(Base):
    __tablename__ = "run"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(unique=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"))
    status: Mapped[str] = mapped_column(default=RunStatus.QUEUED.value)
    title: Mapped[str] = mapped_column(Text)  # snapshot of the ticket at start
    description: Mapped[str] = mapped_column(Text, default="")
    require_plan_approval: Mapped[bool] = mapped_column(default=True)
    runner_id: Mapped[int | None] = mapped_column(ForeignKey("runner.id"))
    retry_of: Mapped[int | None] = mapped_column(ForeignKey("run.id"))
    step: Mapped[str] = mapped_column(default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    parked_until: Mapped[datetime | None]
    pr_number: Mapped[int | None]
    pr_url: Mapped[str | None]
    pr_state: Mapped[str | None]  # open, merged or closed
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)
    task: Mapped[Task] = relationship()

    __table_args__ = (
        # The database itself refuses a second active run for a task.
        Index(
            "one_active_run_per_task",
            "task_id",
            unique=True,
            postgresql_where=text(f"status NOT IN {TERMINAL!r}"),
        ),
    )

    @property
    def public_id(self) -> str:
        return f"RUN-{self.id}"


class Event(Base):
    __tablename__ = "event"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), index=True)
    seq: Mapped[int]
    type: Mapped[str]
    payload: Mapped[dict[str, Any]]
    at: Mapped[datetime]
    __table_args__ = (UniqueConstraint("run_id", "seq"),)


class Job(Base):
    __tablename__ = "job"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), index=True)
    status: Mapped[str] = mapped_column(default="pending")  # pending, leased, done
    decision: Mapped[dict[str, Any] | None]
    epoch: Mapped[int] = mapped_column(default=0)  # also counts deliveries
    runner_id: Mapped[int | None] = mapped_column(ForeignKey("runner.id"))
    lease_expires_at: Mapped[datetime | None]
    run: Mapped[Run] = relationship()


class Approval(Base):
    __tablename__ = "approval"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), index=True)
    kind: Mapped[str]  # plan or diff
    content_hash: Mapped[str]
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(default="pending")
    comment: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime | None]
    __table_args__ = (UniqueConstraint("run_id", "kind", "content_hash"),)


class Artifact(Base):
    __tablename__ = "artifact"
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"), primary_key=True)
    name: Mapped[str] = mapped_column(primary_key=True)
    content: Mapped[str] = mapped_column(Text)


class Outbox(Base):
    """Messages for Jira, kept until they are delivered."""

    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    dedupe_key: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str]  # jira_comment or jira_transition
    payload: Mapped[dict[str, Any]]
    attempts: Mapped[int] = mapped_column(default=0)
    available_at: Mapped[datetime] = mapped_column(default=now)
    sent_at: Mapped[datetime | None]
    error: Mapped[str] = mapped_column(Text, default="")


class IdempotencyKey(Base):
    __tablename__ = "idempotency_key"
    key: Mapped[str] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))
    task_key: Mapped[str]


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[str]
    subject: Mapped[str]
    at: Mapped[datetime] = mapped_column(default=now)
