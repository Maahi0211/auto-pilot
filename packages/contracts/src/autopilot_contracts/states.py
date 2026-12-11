"""Task and run state machines (ARCHITECTURE.md section 14)."""

from collections.abc import Mapping
from enum import StrEnum


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    PARKED = "parked"
    NEEDS_CLARIFICATION = "needs_clarification"
    PR_CREATED = "pr_created"
    FAILED = "failed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"

    @property
    def is_terminal(self) -> bool:
        return not RUN_TRANSITIONS[self]


class TaskState(StrEnum):
    DISCOVERED = "discovered"
    READY = "ready"
    BLOCKED = "blocked"
    ACTIVE = "active"
    IN_REVIEW = "in_review"
    DONE = "done"


_R = RunStatus
RUN_TRANSITIONS: Mapping[RunStatus, frozenset[RunStatus]] = {
    _R.QUEUED: frozenset({_R.RUNNING, _R.CANCELLED}),
    _R.RUNNING: frozenset(
        {
            _R.QUEUED,
            _R.AWAITING_APPROVAL,
            _R.PARKED,
            _R.NEEDS_CLARIFICATION,
            _R.PR_CREATED,
            _R.FAILED,
            _R.CANCELLED,
        }
    ),
    _R.AWAITING_APPROVAL: frozenset({_R.QUEUED, _R.REJECTED, _R.CANCELLED}),
    _R.PARKED: frozenset({_R.QUEUED, _R.CANCELLED}),
    _R.NEEDS_CLARIFICATION: frozenset(),
    _R.PR_CREATED: frozenset(),
    _R.FAILED: frozenset(),
    _R.REJECTED: frozenset(),
    _R.CANCELLED: frozenset(),
}

_T = TaskState
TASK_TRANSITIONS: Mapping[TaskState, frozenset[TaskState]] = {
    _T.DISCOVERED: frozenset({_T.READY, _T.BLOCKED}),
    _T.READY: frozenset({_T.ACTIVE, _T.BLOCKED}),
    _T.BLOCKED: frozenset({_T.READY}),
    _T.ACTIVE: frozenset({_T.READY, _T.BLOCKED, _T.IN_REVIEW}),
    _T.IN_REVIEW: frozenset({_T.DONE, _T.READY}),
    _T.DONE: frozenset(),
}


class IllegalTransition(ValueError):
    pass


def transition_run(current: RunStatus, target: RunStatus) -> RunStatus:
    if target not in RUN_TRANSITIONS[current]:
        raise IllegalTransition(f"run cannot move from {current} to {target}")
    return target


def transition_task(current: TaskState, target: TaskState) -> TaskState:
    if target not in TASK_TRANSITIONS[current]:
        raise IllegalTransition(f"task cannot move from {current} to {target}")
    return target
