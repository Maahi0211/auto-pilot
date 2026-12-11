---
title: Testing Strategy
updated: 2026-12-11
tags: [autopilot, development, testing]
---

# Testing Strategy

Levels: ARCHITECTURE.md section 24. `./scripts/check.sh`: 258 tests pass; 3 real-Claude and 1 browser test are skipped unless asked for (2026-12-11). API tests need the database and use `autopilot_test`. Sandbox tests need Docker and `python:3.13-slim` and are skipped without them, so read the skip list. Tests live in `packages/*/tests` and `apps/api/tests`.

- A **fake provider** with scripted behaviours (success, bad output, usage limit, hang, malicious edit) drives most engine tests.
- Real-CLI tests are marked and skipped by default because they use subscription quota.
- A fixture repository with a known bug and tests anchors end-to-end checks.
- Integration tests use real PostgreSQL, not SQLite, because queue behaviour depends on it.
- Failure tests are required for M3: kill during each side-effect node, stale lease, duplicate request.
