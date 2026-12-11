---
title: Current State
updated: 2026-12-11
tags: [autopilot, progress, handoff]
---

# Current State

**Works:** `scripts/start.sh` (database, API, portal) and `ap runner start`. Connect Jira and GitHub, map a repository, sync issues, run from CLI or portal, approve the plan, get a draft PR, Jira comment and status, merge detection.
**Unverified:** anything against real Jira Cloud or real GitHub (including authenticated HTTPS push and draft PRs); usage-limit and signed-out output; dependency setup that downloads packages.
**Not implemented:** Codex, scheduling, eligibility scoring, review of others' PRs, CI repair, webhooks.
**Branch / commit:** `main`, no commits yet.
**Active task:** none. Waiting for the owner's first real run.

**Test:** `./scripts/check.sh`: 258 passed, 4 skipped (3 real-Claude, 1 browser), portal build and type check ok. Real-Claude tests: 3 passed. Browser test: 1 passed.

## Context a new session needs
- Owner chose Claude only for now. Docker client is at `~/.docker/bin/docker`.
- The owner has been asked about a first commit and has not approved one.
- Never ask the owner to paste tokens into chat; they enter them in Settings or `ap connect`.
- Validate and publish the recorded tree, never the live workspace.
- The API must not import `engine`.
- `CLAUDE.md` starts with the owner's own rule about documenting all code. Keep it.
- API tests use a separate `autopilot_test` database and destroy its contents.
