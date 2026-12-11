---
title: Backend Architecture
updated: 2026-12-11
tags: [autopilot, architecture, backend]
---

# Backend Architecture

Supplements ARCHITECTURE.md section 13. Not implemented.

## Domain modules

`auth`, `organizations`, `integrations`, `repositories`, `tasks`, `runs`, `events`, `approvals`, `pull_requests`, `automations`, `runners`, `jobs`, `analytics`, `webhooks`.

Create a module only when its first feature is built.

## Background loops

| Loop | Interval | Job |
|---|---|---|
| Lease reaper | 15 s | Requeue or fail expired jobs |
| Outbox | 5 s | Jira comments and transitions, with backoff |
| PR poller | 60 s | PR state and checks |
| Scheduler (M6) | 30 s | Fire due automation rules |

Each takes a PostgreSQL advisory lock.

## SSE

Events are read from `execution_event` by sequence; `Last-Event-ID` resumes. Start with a short poll of the table; add `LISTEN/NOTIFY` only if latency misses NFR-3.

Related: [[Database-Design]] · [[API-Design]] · [[ADR-0007-Job-Coordination]]
