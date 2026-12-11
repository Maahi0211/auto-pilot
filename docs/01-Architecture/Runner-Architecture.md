---
title: Runner Architecture
updated: 2026-12-11
tags: [autopilot, architecture, runner]
---

# Runner Architecture

Supplements ARCHITECTURE.md section 10. Not implemented.

| Module | Responsibility |
|---|---|
| `daemon` | Lifecycle, signals, startup recovery |
| `job_poller` | Long-poll claim, capacity |
| `heartbeat` | Capabilities, cancel and kill-switch delivery |
| `executor` | Run or resume a graph, enforce timeouts |
| `event_buffer` | Disk-backed ordered upload |

## Recovery on start

1. List local runs without a terminal state.
2. Ask the API whether each is still assigned to this runner.
3. Kill any orphaned agent processes recorded for it.
4. Verify the workspace hash, then resume or report `workspace_lost`.

## Cancellation

Agents start in their own process group. Cancel sends SIGTERM to the group, then SIGKILL after 5 s.

## Capabilities reported

OS, provider name, version, sign-in state, container runtime availability. No account identifiers.

Related: [[Task-Execution]] · [[ADR-0004-Local-Runner]]
