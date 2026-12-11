---
title: Deployment Architecture
updated: 2026-12-11
tags: [autopilot, architecture, deployment]
---

# Deployment Architecture

Diagram: ARCHITECTURE.md section 23. `docker-compose.yml` runs PostgreSQL only; start it with `scripts/dev-db.sh`. Nothing connects to it yet.

| Process | Where | Port |
|---|---|---|
| PostgreSQL | Compose | 5432, localhost only |
| API | Compose, or host in development | 8000, localhost only |
| Portal | Compose, or host in development | 3000, localhost only |
| Runner | Host only | none inbound |

Secrets come from `.env` (never committed) and the OS keychain. The integration encryption key is generated at setup. Back up PostgreSQL and `~/.autopilot` together if in-flight runs matter.
