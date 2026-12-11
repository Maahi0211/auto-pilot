---
title: Blockers and Risks
updated: 2026-12-11
tags: [autopilot, progress, blockers]
---

# Blockers and Risks

## Blockers

| ID | Blocker | Blocks | Needed |
|---|---|---|---|
| B-5 | Jira not yet connected by the owner | AP-0035, AP-0044 | connect in Settings |
| B-6 | GitHub not yet connected; no test repository chosen | AP-0035, AP-0044 | connect in Settings |

## Risks

| ID | Risk | Response |
|---|---|---|
| R-1 | Provider terms or billing change; a billing change for `claude -p` was announced and paused in 2026 | provider abstraction; re-check before M6 |
| R-2 | Pro plan limits too small for real throughput | concurrency 1, parking, caps |
| R-3 | Restricted mode changes in a later Claude Code version (it behaved as designed on 2.1.337) | repeat the AP-0004 checks on upgrade |
| R-4 | Codex cannot be confined for reads | keep experimental, or containerize |
| R-5 | CLI output formats change between versions | record version, contract tests, tolerant parsing |
| R-6 | Prompt injection | ARCHITECTURE.md section 20 |
| R-7 | Scope is large for the team size | vertical slice first; cut M6 items before MVP quality |
| R-8 | Weak repository tests let wrong changes pass | review stage, draft PRs, human merge |

Open questions: [[Requirements]].
