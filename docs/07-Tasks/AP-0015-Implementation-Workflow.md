---
id: AP-0015
title: Implementation graph with checkpoints
status: completed
priority: high
phase: M2
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0010, AP-0012, AP-0013, AP-0014]
tags: [autopilot, task]
---

# AP-0015 — Implementation graph with checkpoints

## Objective
One task in plain text becomes a validated, reviewed patch.

## Acceptance Criteria
- [x] Resumes after the process is killed
- [x] Approval interrupts work

## Files Changed
`engine/workflow/`, `engine/prompts/`, `scripts/run_task.py`, `examples/practice-project/`, `test_workflow.py`

## Testing
`./scripts/check.sh`: 232 passed, 2 skipped (live). Live tests: 2 passed. One real run of `run_task.py --demo` with Haiku reached `ready_to_publish`; the plan approval was typed by the development agent.

## Completion Notes
Interactive terminal use has not been tried by a person. Resume after a usage limit is manual. `plan.md` and `change.patch` are not redacted (a patch with a recognised secret is refused). Cancel is a token; the script offers only Ctrl-C.

## Related Notes
- [[LangGraph-Architecture]] · [[Dashboard]]
