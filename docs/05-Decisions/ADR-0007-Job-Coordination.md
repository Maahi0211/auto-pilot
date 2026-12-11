---
id: ADR-0007
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0007 — PostgreSQL queue and in-process scheduler, no Redis or Celery

## Context
The brief proposes Redis, job leasing, Celery and Celery Beat. Runners pull jobs over HTTPS and are not Celery workers, so leasing must be built regardless.

## Options Considered
Redis + Celery + Beat; PostgreSQL queue; a third-party Postgres queue library.

## Decision
A `job` table claimed with `FOR UPDATE SKIP LOCKED`, leases in the same database, asyncio background loops in the API.

## Rationale
One datastore; run and job created in one transaction; fewer processes to start.

## Consequences
We own lease, retry and cron logic. A cron-parsing dependency is needed in M6.

## Risks
Heavy background work could slow the API: move loops to a separate process of the same codebase.

## Related Documents
- [[Backend-Architecture]]
