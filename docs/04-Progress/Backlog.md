---
title: Backlog
updated: 2026-12-11
tags: [autopilot, progress, backlog]
---

# Backlog

Priority: P0 needed for the next demonstrable step, P1 needed for the milestone, P2 can slip. Where a task document exists it owns the status; otherwise the task is `planned` and gets a document when it becomes `ready`.

## M1 Foundation and spikes

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| [[AP-0001-Project-Foundation\|AP-0001]] | Git, uv workspace, lint, types, tests | P0 | AP-0000 | one command runs all checks green |
| [[AP-0002-Contracts\|AP-0002]] | Shared schemas and state enums | P0 | 0001 | transitions tested |
| [[AP-0003-Provider-Interface\|AP-0003]] | Provider interface, fake provider, `ap doctor` | P0 | 0002 | contract tests pass; doctor reports both providers |
| [[AP-0004-Claude-Code-Spike\|AP-0004]] | Verify Claude Code invocation and isolation | P0 | 0001 | every question answered with evidence |
| [[AP-0005-Codex-Spike\|AP-0005]] | Verify Codex invocation and isolation | P1 | 0001, Codex repair | same |
| [[AP-0006-PostgreSQL-Compose\|AP-0006]] | Compose file with PostgreSQL | P1 | 0001, runtime | database starts and accepts a test connection |
| [[AP-0007-Validation-Container\|AP-0007]] | Validation container spike | P0 | runtime | tests run with no network, no credentials, limits enforced |
| [[AP-0008-Repository-Config\|AP-0008]] | `autopilot.yaml` schema and example | P1 | 0002 | invalid files rejected with clear errors |

## M2 Execution core

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| [[AP-0010-Claude-Code-Adapter\|AP-0010]] | Claude Code adapter | P0 | 0003, 0004 | contract tests; timeout, cancel, limit classified |
| AP-0011 | Codex adapter | P1 | 0003, 0005 | same |
| [[AP-0012-Workspace-Manager\|AP-0012]] | Workspace manager | P0 | 0002 | escape tests pass; cleanup works |
| [[AP-0013-Validation-Engine\|AP-0013]] | Validation engine with baseline | P0 | 0007, 0008 | results independent of agent output; dependency-install step defined |
| [[AP-0014-Policy-Engine\|AP-0014]] | Policy engine on diffs | P0 | 0008 | protected, forbidden and secret cases tested |
| [[AP-0015-Implementation-Workflow\|AP-0015]] | Implementation graph with SQLite checkpoints | P0 | 0010, 0012, 0013, 0014 | resumes after kill; interrupts work |
| [[AP-0016-Events-and-Redaction\|AP-0016]] | Event model and redaction | P1 | 0002 | secrets removed in tests |

## M3 Control plane and runner

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| [[AP-0020-FastAPI-Skeleton\|AP-0020]] | FastAPI skeleton, migrations | P0 | 0006 | upgrade from empty database |
| [[AP-0021-Authentication\|AP-0021]] | Auth, tokens, `ap login` | P0 | 0020 | unauthorized requests refused |
| [[AP-0022-Runs-and-Idempotency\|AP-0022]] | Runs, reservation, idempotency | P0 | 0020 | duplicate active run returns conflict |
| [[AP-0023-Job-Queue\|AP-0023]] | Job queue, leases, reaper | P0 | 0022 | concurrent claim and stale epoch tests |
| [[AP-0024-Runner\|AP-0024]] | Runner registration, heartbeat, executor | P0 | 0015, 0023 | queued run executes end to end |
| [[AP-0025-Events-and-Streaming\|AP-0025]] | Events and SSE; `ap runs` | P0 | 0016, 0024 | live logs resume after reconnect |
| [[AP-0026-Approvals-and-Control\|AP-0026]] | Approvals, cancel, retry, kill switch | P0 | 0024 | capacity freed while waiting |

## M4 Integrations and CLI

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| [[AP-0030-Jira-Integration\|AP-0030]] | Jira connect, sync, `ap tasks` | P0 | 0021 | filters and paging tested against a fake |
| [[AP-0031-Repository-Connection\|AP-0031]] | Repository connect and mapping | P0 | 0021, 0008 | `ap repo` works |
| [[AP-0032-Publisher\|AP-0032]] | Trusted publisher and draft PR | P0 | 0015, 0031 | retry creates no duplicate |
| [[AP-0033-Jira-Updates\|AP-0033]] | Jira outbox updates | P0 | 0030, 0032 | exactly one comment after retries |
| [[AP-0034-PR-Polling\|AP-0034]] | PR status polling | P1 | 0032 | merge moves task to done |
| [[AP-0035-CLI-End-to-End\|AP-0035]] | CLI end-to-end, JSON, exit codes | P0 | 0033 | CLI criteria in [[Scope]] pass |

## M5 Minimal portal

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| [[AP-0040-Portal-Shell\|AP-0040]] | Next.js shell, login, generated client | P0 | 0021 | authenticated navigation |
| [[AP-0041-Portal-Tasks\|AP-0041]] | Tasks page and run launch | P0 | 0040, 0030 | run starts from portal |
| [[AP-0042-Portal-Run-Detail\|AP-0042]] | Run detail: logs, plan, results, approval | P0 | 0040, 0026 | matches CLI state |
| [[AP-0043-Portal-Repositories\|AP-0043]] | Repositories page | P2 | 0040, 0031 | connect and configure |
| [[AP-0044-Browser-MVP-Flow\|AP-0044]] | Playwright MVP flow | P0 | 0041, 0042 | all [[Scope]] criteria checked |

## M6 Intelligent automation

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| AP-0050 | Eligibility scoring and recommendations | P1 | 0044 | every score lists its factors |
| AP-0051 | Scheduler and automation rules, with terms check | P1 | 0044 | no double firing; timezone tests |
| AP-0052 | Review of any PR | P1 | 0044 | structured findings posted once per SHA |
| AP-0053 | Verified webhooks | P2 | 0034 | bad signature and replay rejected |
| AP-0054 | CI repair | P2 | 0052 | bounded; escalates |
| AP-0055 | Review feedback resolution | P2 | 0054 | only authorized comments |
| AP-0056 | Remaining portal pages | P2 | 0050 to 0052 | pages in [[Frontend-Portal]] |

## M7 Reliability and release

| ID | Task | P | Depends on | Accepted when |
|---|---|---|---|---|
| AP-0060 | Security review | P0 | M6 | findings fixed or accepted in writing |
| AP-0061 | Recovery, cancel, duplicate test suite | P0 | M6 | passes repeatedly |
| AP-0062 | Analytics | P2 | M6 | figures traceable to rows |
| AP-0063 | Packaging, name check, install docs | P1 | 0060 | clean-machine install works |
