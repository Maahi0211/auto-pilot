---
id: AP-0006
title: PostgreSQL in Compose
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0001]
tags: [autopilot, task]
---

# AP-0006 — PostgreSQL in Compose

## Objective
A local database for the control plane.

## Acceptance Criteria
- [x] Database starts and accepts a test connection

## Files Changed
`docker-compose.yml`, `scripts/dev-db.sh`

## Testing
`dev-db.sh up` reached healthy; `check` returned PostgreSQL 18.7; a wrong password was refused; port bound to 127.0.0.1; stopped afterwards.

## Completion Notes
`.env` holds a generated password, mode 600, ignored by git. Nothing uses the database until M3.

## Related Notes
- [[Deployment-Architecture]] · [[Dashboard]]
