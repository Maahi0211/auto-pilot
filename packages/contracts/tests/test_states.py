import itertools

import pytest
from autopilot_contracts.states import (
    RUN_TRANSITIONS,
    TASK_TRANSITIONS,
    IllegalTransition,
    RunStatus,
    TaskState,
    transition_run,
    transition_task,
)

# Written out independently of the implementation, from ARCHITECTURE.md section 14.
ALLOWED_RUN = {
    ("queued", "running"),
    ("queued", "cancelled"),
    ("running", "queued"),
    ("running", "awaiting_approval"),
    ("running", "parked"),
    ("running", "needs_clarification"),
    ("running", "pr_created"),
    ("running", "failed"),
    ("running", "cancelled"),
    ("awaiting_approval", "queued"),
    ("awaiting_approval", "rejected"),
    ("awaiting_approval", "cancelled"),
    ("parked", "queued"),
    ("parked", "cancelled"),
}


@pytest.mark.parametrize(("current", "target"), list(itertools.product(RunStatus, RunStatus)))
def test_every_run_transition(current: RunStatus, target: RunStatus) -> None:
    if (current.value, target.value) in ALLOWED_RUN:
        assert transition_run(current, target) is target
    else:
        with pytest.raises(IllegalTransition):
            transition_run(current, target)


def test_terminal_run_states() -> None:
    assert {s.value for s in RunStatus if s.is_terminal} == {
        "needs_clarification",
        "pr_created",
        "failed",
        "rejected",
        "cancelled",
    }


def test_every_state_has_a_transition_entry() -> None:
    assert set(RUN_TRANSITIONS) == set(RunStatus)
    assert set(TASK_TRANSITIONS) == set(TaskState)


def test_creating_a_pr_does_not_finish_a_task() -> None:
    with pytest.raises(IllegalTransition):
        transition_task(TaskState.ACTIVE, TaskState.DONE)
    assert transition_task(TaskState.ACTIVE, TaskState.IN_REVIEW) is TaskState.IN_REVIEW
