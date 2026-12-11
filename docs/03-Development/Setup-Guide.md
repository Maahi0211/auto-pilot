---
title: Setup Guide
updated: 2026-12-11
tags: [autopilot, development, setup]
---

# Setup Guide

## First-time use

Needs: Docker running, Claude Code signed in, Node. Everything else is installed into the project.

```bash
scripts/start.sh                 # database, API and portal; leave it running
```

Open http://127.0.0.1:3000, choose a password, then:

1. **Settings:** connect Jira (site, email, [API token](https://id.atlassian.com/manage-profile/security/api-tokens)) and GitHub (a [fine-grained token](https://github.com/settings/personal-access-tokens) for chosen repositories, with Contents and Pull requests read and write).
2. **Repositories:** add `owner/name` and its Jira project key. The repository needs an `autopilot.yaml` (see `autopilot.example.yaml`), or paste one into the form.
3. In a second terminal:

```bash
source .venv/bin/activate
ap login                         # same password
ap runner start                  # leave it running
```

4. **Tasks:** Sync from Jira, press Run. Or `ap tasks list` and `ap run KEY-1`.

Use a **throwaway repository and test issue first**: this flow has not yet run against real Jira or GitHub.

- Jira: use "Create API token", not "Create API token with scopes"; Auto-Pilot calls your site address, which scoped tokens do not use.
- GitHub: some private repositories on free plans refuse draft pull requests. The run then fails with that message and the branch stays pushed.

Never paste tokens into a chat or commit them. Enter them only in Settings or `ap connect`.

## Checks and developer commands

```bash
./scripts/check.sh          # all checks
.tools/bin/uv run ap doctor # coding agents on this machine
./scripts/dev-db.sh up      # local PostgreSQL (also: check, down)

# one task end to end on the practice project (uses your Claude plan)
.tools/bin/uv run python scripts/run_task.py --demo --model haiku

# browser test (first: PLAYWRIGHT_BROWSERS_PATH=.tools/browsers .venv/bin/playwright install chromium)
AUTOPILOT_BROWSER_TESTS=1 PLAYWRIGHT_BROWSERS_PATH=$PWD/.tools/browsers .tools/bin/uv run pytest -m browser

# opt-in tests that call real Claude Code and use subscription quota
AUTOPILOT_LIVE_TESTS=1 .tools/bin/uv run pytest -m live
```

If `uv` is not installed system-wide:

```bash
python3.13 -m venv .tools && .tools/bin/pip install uv
```

## Found on the development machine before M1 (macOS, 2026-12-11)

| Tool | State |
|---|---|
| Claude Code | 2.1.337, signed in with a Pro plan |
| Codex CLI | **broken**: cask 0.130.0 folder is empty |
| git | 2.39.5 |
| Node | 25.6.1 (odd-numbered release; use an LTS line) |
| Python | 3.14.3 (project will pin 3.13) |
| Homebrew | present |
| uv, pnpm, Docker-compatible runtime, PostgreSQL | **missing** |
| gh, redis, pipx | missing; not required by this design (pipx only for later distribution) |

## To install (you run these; nothing was installed during M0)

- [ ] Repair Codex (deferred)
- [x] uv (project-local, in `.tools/`)
- [ ] A Node LTS release (Node 25 works so far; pnpm is installed into `.tools/` by `start.sh`)
- [x] Docker Desktop 29.10.1 (client in `~/.docker/bin`; add to PATH if `docker` is not found)

Check current install instructions on each project's site. Jira and GitHub tokens are needed only from M4. See [[Troubleshooting]].
