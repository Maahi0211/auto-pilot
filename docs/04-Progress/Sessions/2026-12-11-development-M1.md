---
date: 2026-12-11
tags: [autopilot, session]
---

# Session 2026-12-11, M1 development

## Objective
Start development and keep `tracker.md` updated.

## Tasks
AP-0001, AP-0002, AP-0003, AP-0004, AP-0008.

## Work completed
Python workspace, shared contracts, process runner, provider interface and fake, CLI detection, `ap doctor`, config parsing, Claude Code isolation tests.

## Files created or modified
[[Code-Map]]; `tracker.md`; documentation updates.

## Decisions
mypy as type checker. `ap doctor` may use the engine directly. Ruff does not format Markdown (it had re-wrapped one code sample in ARCHITECTURE.md).

## Commands executed
`pip install uv` into `.tools/`; `git init -b main`; `uv sync`; `ruff`; `mypy`; `pytest`; `ap doctor`; five short `claude -p` runs on Haiku in a temporary folder.

## Tests and results
`./scripts/check.sh` from a fresh `.venv`: clean, 132 passed. Spike results in [[Claude-Code-Integration]].

## Issues and blockers
One batch of tool calls came back as rejected; nothing from it had been written and it was re-run. Codex and container runtime still unavailable.

## Remaining work
AP-0005, AP-0006, AP-0007.

## Next steps
[[Next-Steps]]
