---
title: Code Map
updated: 2026-12-11
tags: [autopilot, development]
---

# Code Map

Project rule (see `CLAUDE.md`): every piece of code written is recorded here.

## Source

| Path | What it does | Task | Tests |
|---|---|---|---|
| `packages/contracts/src/autopilot_contracts/states.py` | Run and task statuses and allowed transitions | AP-0002 | `contracts/tests/test_states.py` |
| `…/autopilot_contracts/agents.py` | Agent modes, request, event, result, error categories, provider status | AP-0002 | `contracts/tests/test_models.py` |
| `…/autopilot_contracts/events.py` | Event envelope, review finding, severity | AP-0002 | `contracts/tests/test_models.py` |
| `…/autopilot_contracts/config.py` | `autopilot.yaml` schema; refuses unknown keys, auto-merge and branches outside `autopilot/` | AP-0008 | `engine/tests/test_config.py` |
| `packages/engine/src/autopilot_engine/process.py` | Subprocess without shell: stdin, env allowlist, output cap, timeout and cancel of the process group | AP-0003 | `engine/tests/test_process.py` |
| `…/autopilot_engine/providers/base.py` | `CodingAgentProvider` protocol | AP-0003 | via contract tests |
| `…/autopilot_engine/providers/fake.py` | Scripted provider for tests | AP-0003 | `engine/tests/test_provider_contract.py` |
| `…/autopilot_engine/providers/probe.py` | Detects `claude` and `codex`: install, version, sign-in | AP-0003 | `engine/tests/test_probe.py` |
| `…/autopilot_engine/config.py` | Parses `autopilot.yaml` with readable errors and a size limit | AP-0008 | `engine/tests/test_config.py` |
| `packages/cli/src/autopilot_cli/main.py` | `ap doctor [--json]`; exit 7 if no agent is usable | AP-0003 | `cli/tests/test_doctor.py` |
| `…/autopilot_engine/providers/claude.py` | Claude Code adapter: locked-down flags, prompt on stdin, tool-grant check, events, error classification | AP-0010 | `test_claude_provider.py`, `test_provider_contract.py` |
| `…/autopilot_engine/workspace.py` | Per-run bare clone and plain checkout; snapshot to a git tree; unsafe-path detection; materialize; cleanup | AP-0012 | `test_workspace.py` |
| `…/autopilot_engine/docker.py` | Finds the Docker client, builds its environment, pulls images | AP-0007 | via `test_sandbox.py` |
| `…/autopilot_engine/sandbox.py` | Runs commands in a locked-down container on a copy of the source | AP-0007 | `test_sandbox.py` |
| *(tests only)* `engine/tests/test_pipeline.py` | Workspace, edit (scripted or real Claude), snapshot, sandbox validation | AP-0012 | itself |
| `…/autopilot_engine/redaction.py` | Secret patterns: detection and masking | AP-0016 | `test_policy_events.py` |
| `…/autopilot_engine/events.py` | Redacted, numbered JSON Lines event log | AP-0016 | `test_policy_events.py` |
| `…/autopilot_engine/policies.py` | Allow, needs approval or forbidden, from the final change | AP-0014 | `test_policy_events.py` |
| `…/autopilot_engine/validation.py` | Dependency setup on base, then tests on a recorded tree without network | AP-0013 | `test_validation.py` |
| `…/autopilot_engine/prompts/` | Prompt templates; wraps untrusted text | AP-0015 | via `test_workflow.py` |
| `…/autopilot_engine/workflow/implementation.py` | The LangGraph implementation graph | AP-0015 | `test_workflow.py` |
| `…/autopilot_engine/workflow/runner.py` | Start, approve and resume runs with SQLite checkpoints | AP-0015 | `test_workflow.py` |
| `…/autopilot_contracts/config_file.py` | `autopilot.yaml` parser (moved here so the API can use it; `engine/config.py` re-exports) | AP-0031 | `engine/tests/test_config.py` |
| `…/autopilot_contracts/protocol.py` | Runner protocol messages | AP-0024 | `test_end_to_end.py` |
| `…/autopilot_engine/publisher.py` | Commit the validated tree, push to `autopilot/…` without force, open a draft PR; safe to repeat | AP-0032 | `test_publisher.py` |
| `…/autopilot_engine/workspace.py`, `workflow/runner.py` (changed) | Authenticated clone, `commit`/`push`; `execute()` starts or resumes as needed; fallback config | AP-0024, 0032 | `test_workflow.py`, `test_end_to_end.py` |
| `…/autopilot_engine/workflow/implementation.py` (changed) | Writes the diff before asking to approve it; short file paths in events | AP-0026 | `test_end_to_end.py` |
| `packages/client/src/autopilot_client/` | `api.py` HTTP client; `local.py` files under `~/.autopilot` | AP-0021 | `test_end_to_end.py` |
| `packages/runner/src/autopilot_runner/daemon.py` | Claim, lease renewal, event upload, execute, publish, report | AP-0024 | `test_end_to_end.py` |
| `packages/cli/src/autopilot_cli/common.py` | Exit codes, `--json`, `--no-input`, safe printing | AP-0035 | `test_end_to_end.py` |
| `…/autopilot_cli/setup.py` | `login`, `logout`, `connect`, `repo`, `tasks`, `pr`, `config` | AP-0021, 0030, 0031 | `test_end_to_end.py` |
| `…/autopilot_cli/runs.py` | `run`, `runs list/show/logs/approve/reject/revise/cancel/retry` | AP-0025, 0026 | `test_end_to_end.py` |
| `…/autopilot_cli/runner.py` | `runner register/start/stop/status` | AP-0024 | manual rehearsal |
| `…/autopilot_cli/main.py` (changed) | `doctor` (now also checks the API), `pause`, `resume`, `open` | AP-0035 | `test_doctor.py` |
| `apps/api/src/autopilot_api/main.py`, `settings.py` | App factory, host and origin checks, error mapping, settings | AP-0020 | `test_security.py` |
| `apps/api/src/autopilot_api/models.py`, `db.py`, `migrations/` | Tables, one-active-run index, Alembic migration `0001` | AP-0020 | every API test migrates an empty database |
| `apps/api/src/autopilot_api/security.py` | scrypt passwords, token hashes, Fernet encryption | AP-0021 | `test_security.py` |
| `apps/api/src/autopilot_api/services.py` | Run rules, queue and leases, approvals, outbox, PR polling | AP-0022, 0023, 0026, 0033, 0034 | `test_end_to_end.py` |
| `apps/api/src/autopilot_api/background.py` | In-process scheduler | AP-0023 | services tested; loop exercised in rehearsal |
| `apps/api/src/autopilot_api/jira.py`, `github.py` | Jira and GitHub REST calls | AP-0030, 0031 | `test_security.py`, `test_end_to_end.py` |
| `apps/api/src/autopilot_api/routes/`, `views.py` | `/api/v1` for owner and runner; response shapes | AP-0021 to 0026 | `test_security.py`, `test_end_to_end.py` |
| `apps/portal/app/` | Pages: tasks, runs, run detail, repositories, settings | AP-0041 to 0043 | `test_portal.py` |
| `apps/portal/components/shell.tsx`, `ui.tsx` | Sign-in, navigation, shared controls | AP-0040 | `test_portal.py` |
| `apps/portal/lib/api.ts` | Typed fetch with CSRF header | AP-0040 | `test_portal.py` |
| *(tests)* `apps/api/tests/` | `conftest.py` whole stack; `stand_ins.py` fake Jira, GitHub, agent; `test_end_to_end.py`, `test_security.py`, `test_publisher.py`, `test_portal.py` (browser) | AP-0044 | themselves |

Each package also has `__init__.py` and `py.typed`.

## Configuration and scripts

| Path | Purpose |
|---|---|
| `pyproject.toml`, `packages/*/pyproject.toml` | uv workspace, dependencies, Ruff, mypy, pytest |
| `.python-version` | Pins Python 3.13 |
| `uv.lock` | Locked dependency versions |
| `scripts/check.sh` | Sync, format check, lint, types, tests |
| `docker-compose.yml` | Local PostgreSQL 18, localhost only (AP-0006) |
| `scripts/dev-db.sh` | Start, check and stop the database; creates `.env` with a random password (AP-0006) |
| `scripts/run_task.py` | Run a plain-text task to a patch; `--demo`, `--repo`, `--resume` (AP-0015) |
| `examples/practice-project/` | Small project used by `--demo` (AP-0015) |
| `autopilot.example.yaml` | Example repository configuration (tested) |
| `.gitignore`, `.env.example` | Local state excluded; no secrets |
| `scripts/start.sh` | One command: database, API, portal (AP-0040) |
| `apps/portal/{package.json, pnpm-lock.yaml, next.config.ts, tsconfig.json, postcss.config.mjs, app/globals.css}` | Portal build; proxy to the API; agent-file generation off |
| `apps/api/pyproject.toml`, `packages/{client,runner}/pyproject.toml` | New packages |
