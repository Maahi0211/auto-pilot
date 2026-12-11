---
title: Requirements
updated: 2026-12-11
tags: [autopilot, project, requirements]
---

# Requirements

Numbered requirements (FR-1 to FR-11, NFR-1 to NFR-7) are in sections 2 and 3 of [ARCHITECTURE.md](../../ARCHITECTURE.md). Feature detail is in [[Feature-Index]].

## Binding constraints

- No OpenAI or Anthropic API keys; use authenticated CLIs non-interactively.
- Never collect or redistribute provider tokens.
- Respect subscription limits and usage policies.
- Provider interface must allow API providers later.
- Local operation without paid cloud services.
- No premature microservices.

## Gaps found in the brief, and the resolution

| Gap or conflict | Resolution |
|---|---|
| "Untrusted runner gets no database access" vs PostgreSQL checkpointer | Checkpoints in runner-local SQLite |
| Webhooks vs local-only deployment | Poll first, webhooks later |
| Plan approval only, but sensitive changes are known after implementation | Second approval gate on the diff |
| "Auto-Pilot Core" (backend) vs `packages/core` (library) | Renamed to API and engine |
| Subscription auth vs multi-user product | Runner takes only its owner's jobs |
| Worktrees suggested, but they share `.git` state | Independent clones |
| Agent could edit the commands that validate it | Configuration read from base branch |
| Existing test failures would be blamed on the agent | Baseline validation node |
| Phases built layer by layer, MVP is end to end | Milestones reordered around a vertical slice |

## Open questions for the product owner

| ID | Question | Default assumed |
|---|---|---|
| Q-1 | Just you, or a team or external users? | Just you |
| Q-2 | Jira Cloud or Data Center? | Cloud |
| Q-3 | Which repository and language will be the first real target? | A small fixture repository first |
| Q-4 | Which container runtime may be installed? | Any Docker-compatible one |
| Q-5 | Is `ap` / `autopilot` free on PyPI, and is a public release wanted? | Local use; check before release |
| Q-6 | Which plan or approval rules should be mandatory? | Plan approval on for every run in the MVP |
| Q-7 | License? | None chosen |

Related: [[Scope]] · [[Blockers]]
