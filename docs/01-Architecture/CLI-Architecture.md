---
title: CLI Architecture
updated: 2026-12-11
tags: [autopilot, architecture, cli]
---

# CLI Architecture

Supplements ARCHITECTURE.md section 12 (including exit codes). Not implemented.

- One module per command group in `packages/cli`.
- All calls go through `packages/client`.
- Configuration precedence: flag, environment (`AUTOPILOT_API_URL`), user config file, default `http://127.0.0.1:8000`.
- Repository discovery: nearest `autopilot.yaml`, else match the git remote to a connected repository.
- `--json` prints one JSON document; streaming commands print JSON Lines.
- Human text goes to stderr when `--json` is set.
- `--dry-run` shows the resolved request and policy without creating a run.
- `Ctrl-C` while following logs detaches; it does not cancel the run.

Command list: [[CLI]].
