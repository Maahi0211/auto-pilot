---
title: Task Execution
status: partial
updated: 2026-12-11
tags: [autopilot, feature, execution]
---

# Task Execution

> [!info] State on 2026-12-11
> Built from Jira issue to draft PR with `ap run` or the portal. Codex is deferred; real Jira and GitHub are unverified.

Workflow: ARCHITECTURE.md section 8.


## Run options

Provider per stage, `--plan-only`, `--draft`, `--detach`.

## Repository configuration

`autopilot.yaml`, read from the base branch: project, Jira key, agents per stage, timeout, retries, validation commands, validation image, PR options, protected paths, automation limits. Central policy overrides it. The schema and `autopilot.example.yaml` are produced by AP-0008.

## Artifacts

Ticket snapshot, plan, patch, baseline and validation logs, review findings, event log.

## Rules

- No validation commands configured: the run stops and asks; it does not publish unvalidated code.
- Baseline already failing: stop by default; a repository may allow "no new failures".
- Empty diff: the run fails.

Related: [[Human-Approvals]] · [[Runner-Architecture]]
