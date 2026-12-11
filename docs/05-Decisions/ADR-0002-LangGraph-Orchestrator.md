---
id: ADR-0002
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0002 — LangGraph as workflow orchestrator

## Context
Workflows need branching, bounded loops, long human pauses and restart recovery.

## Options Considered
Hand-written state machine; Temporal; Celery chains; LangGraph.

## Decision
LangGraph inside the runner, with small separate graphs.

## Rationale
Interrupts and checkpointing fit the approval flow; no server to operate; nodes can run subprocesses without an LLM API.

## Consequences
A resumed node re-runs from its start, so side effects need their own idempotent nodes. Files are not checkpointed. The library's evolution is a dependency risk.

## Risks
API changes: pin versions and keep nodes as plain functions so the orchestrator is replaceable.

## Related Documents
- [[LangGraph-Architecture]]
- [[LangGraph-Research]]
