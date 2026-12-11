---
title: Database Design
updated: 2026-12-11
tags: [autopilot, architecture, database]
---

# Database Design

PostgreSQL. Initial proposal; migrations will be the source of truth once written. All tables have `id` (UUID), `created_at`, `updated_at`; tenant tables have `organization_id` (FK, indexed).

| Table | Key columns | Constraints and indexes |
|---|---|---|
| organization | name | |
| user | email, password_hash, role | unique (organization_id, email) |
| access_token | user_id, token_hash, expires_at, revoked_at | unique token_hash |
| integration | kind, config, secret_encrypted | unique (organization_id, kind) |
| repository | full_name, default_branch, jira_project_key, settings | unique (organization_id, full_name) |
| task | jira_key, jira_issue_id, repository_id, state, snapshot, synced_at | unique (organization_id, jira_issue_id); index (state) |
| agent_run | task_id, requested_by, status, providers, base_sha, ticket_snapshot, retry_of, error_category | **unique (task_id) where status not terminal** |
| agent_step | run_id, node, attempt, status, started_at, ended_at | unique (run_id, node, attempt) |
| execution_event | run_id, seq, type, payload | unique (run_id, seq); append-only |
| job | run_id, kind, status, pinned_runner_id, leased_by, lease_epoch, lease_expires_at, deliveries | index (status, created_at) |
| runner | owner_user_id, token_hash, capabilities, last_seen_at, revoked_at | |
| runner_registration | code_hash, expires_at, used_at | single use |
| approval | run_id, kind, content_hash, status, decided_by, comment | unique (run_id, kind, content_hash) |
| artifact | run_id, kind, sha256, size, location | index (run_id) |
| pull_request | repository_id, run_id, number, head_sha, state, checks_state | unique (repository_id, number) |
| pr_review | pull_request_id, head_sha, findings | |
| outbox | kind, dedupe_key, payload, attempts, sent_at | unique dedupe_key |
| idempotency_key | principal_id, key, request_hash, response | unique (principal_id, key) |
| automation_rule | cron, timezone, filters, limits, owner_user_id, enabled | |
| automation_firing | rule_id, scheduled_for, status | unique (rule_id, scheduled_for) |
| webhook_event | delivery_id, type, payload, processed_at | unique delivery_id |
| audit_log | actor_type, actor_id, action, target, detail | append-only; index (organization_id, created_at) |

**Workflow checkpoints** are listed in the brief but are not here: they live in the runner's SQLite file ([[ADR-0006-Persistence]]).

MVP migrations cover everything down to `idempotency_key` plus `audit_log`.
