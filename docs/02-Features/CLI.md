---
title: CLI Commands
status: partial
updated: 2026-12-11
tags: [autopilot, feature, cli]
---

# CLI Commands

> [!info] State on 2026-12-11
> Built: `login`, `logout`, `doctor`, `connect`, `repo`, `tasks`, `run`, `runs`, `pr list/open`, `runner`, `pause`, `resume`, `open`, `config show`. Not built: automation and PR-review commands (M6), `init`, `tasks analyse`, `tasks list --type`, `run --draft`.

| Group | Commands | Milestone |
|---|---|---|
| Setup | `ap init`, `login`, `logout`, `doctor`, `config show` | M1 (`doctor`), M3 |
| Runner | `ap runner register`, `start`, `stop`, `status` | M3 |
| Run | `ap run KEY [--agent claude\|codex] [--plan-only] [--draft] [--detach]` | M3, M4 |
| Runs | `ap runs list`, `show`, `logs --follow`, `approve`, `reject`, `revise`, `cancel`, `retry` | M3 |
| Repositories | `ap repo add`, `list`, `configure`, `remove` | M4 |
| Tasks | `ap tasks list [--type]`, `show`, `analyse`, `recommend` | M4 (`recommend` M6) |
| PRs | `ap pr list`, `open`, `review`, `fix-ci`, `resolve-feedback` | M4 (`list`, `open`), M6 |
| Automation | `ap automation list`, `create`, `pause`, `resume`, `trigger` | M6 |

`revise` is added so the CLI matches the portal's "request revision". Design: [[CLI-Architecture]].
