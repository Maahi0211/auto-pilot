# Auto-Pilot Tracker

**Updated:** 2026-12-11
**Now:** The MVP is built. It needs its first run against your real Jira and GitHub.
**Checks:** `./scripts/check.sh`: 258 passed, 4 skipped. Real-Claude tests: 3 passed. Browser test: 1 passed.

Task documents in `docs/07-Tasks/` hold the detail and own each task's status. This file is the one-page view.

## Milestones

| Milestone | Status |
|---|---|
| M1 Foundation and spikes | done (Codex spike deferred) |
| M2 Execution core | done (Codex adapter deferred) |
| M3 Control plane and runner | done |
| M4 Integrations and CLI | built; AP-0035 in review (real accounts) |
| M5 Minimal portal (MVP) | built; AP-0044 in review (real accounts) |
| M6 Intelligent automation | not started |
| M7 Reliability and release | not started |

## Waiting on you

- [ ] Run `scripts/start.sh`, open http://127.0.0.1:3000, connect Jira and GitHub ([steps](docs/03-Development/Setup-Guide.md))
- [ ] Try one test issue on a throwaway repository
- [ ] Decide whether to make the first git commit (nothing is committed)

## Not proven yet

- Real Jira Cloud and real GitHub (only stand-ins so far)
- Dependency setup that downloads packages during validation
- What Claude Code prints when your plan limit is reached

## Next

Fix whatever the first real run shows.

## Log

- 2026-12-11: Owner said to start development.
- 2026-12-11: AP-0001, 0002, 0003, 0008 done. A batch of file writes was rejected once and re-run.
- 2026-12-11: AP-0004 done. Claude Code restricted mode held in every confinement test run.
- 2026-12-11: Owner installed Docker and chose Claude only for now; Codex deferred.
- 2026-12-11: AP-0006, 0007, 0010, 0012 done. Claude fixed a test bug and the sandbox confirmed it.
- 2026-12-11: AP-0013 to 0016 done. First real end-to-end run succeeded.
- 2026-12-11: Built API, runner, Jira, GitHub, full CLI and portal. Rehearsed issue to draft PR with real Claude against stand-in services.
