---
id: AP-0001
title: Initialize project foundation
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0000]
tags: [autopilot, task, foundation]
---

# AP-0001 — Initialize project foundation

## Objective
A git repository with a Python workspace where lint, type check and tests run with one command.

## Context
Everything else builds on it. The portal's toolchain waits until M5.

## Acceptance Criteria
- [x] `git init` on `main` with a `.gitignore` covering secrets and local state
- [x] uv workspace pinned to Python 3.13 with `packages/contracts`, `packages/engine`, `packages/cli`
- [x] Ruff, a type checker and pytest configured
- [x] One script runs all checks and exits non-zero on failure
- [x] One real smoke test passes
- [x] `.env.example` without secrets
- [x] Setup-Guide and Code-Map updated

## Implementation Plan
- [x] Confirm uv is installed
- [x] Create only the three packages listed
- [x] Add configuration and check script
- [x] Run checks and record output

## Files Changed
`pyproject.toml`, `.python-version`, `uv.lock`, `scripts/check.sh`, `.gitignore`, `.env.example`, package skeletons.

## Testing
`./scripts/check.sh` on 2026-12-11: format, lint and mypy clean; 132 tests passed.

## Decisions
[[ADR-0001-Initial-Architecture]]

## Blockers
None.

## Completion Notes
`uv` was not installed system-wide; it was installed into the ignored `.tools/` folder. Type checker chosen: mypy (strict). Nothing is committed.

## Related Notes
- [[Roadmap]] · [[Architecture-Index]] · [[Dashboard]]
