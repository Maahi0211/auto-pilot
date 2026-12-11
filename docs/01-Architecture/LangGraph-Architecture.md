---
title: LangGraph Architecture
updated: 2026-12-11
tags: [autopilot, architecture, langgraph]
---

# LangGraph Architecture

Graph, node contracts and durability rules: ARCHITECTURE.md section 8. The implementation graph exists in `engine/workflow/`; the other five do not. Checkpoints use `durability="sync"`. LangSmith tracing is forced off so ticket and code content is not sent to a third party.

| Graph | Milestone | Writes code | Interrupts |
|---|---|---|---|
| Implementation | M2, M3 | yes | plan, diff |
| Discovery | M6 | no | none |
| Eligibility | M6 | no | none |
| PR review | M6 | no | optional before posting |
| CI repair | M6 | yes | diff |
| Feedback resolution | M6 | yes | diff |

## Conventions

- One file per node; nodes are plain functions with injected dependencies, testable without a graph.
- State holds IDs, hashes and paths, never secrets or large blobs.
- Version the state schema; a run resumes only on a compatible version.
- Retry counters live in state, not in LangGraph's recursion limit.

Related: [[LangGraph-Research]] · [[ADR-0002-LangGraph-Orchestrator]]
