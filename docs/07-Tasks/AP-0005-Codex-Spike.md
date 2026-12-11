---
id: AP-0005
title: Verify Codex invocation and isolation
status: planned
priority: medium
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0001]
tags: [autopilot, task, spike, security]
---

# AP-0005 — Verify Codex invocation and isolation

## Objective
Same evidence as AP-0004 for `codex exec`.

## Acceptance Criteria
- [ ] Flags confirmed against `codex exec --help` for the installed version
- [ ] Write limits in each sandbox mode
- [ ] Whether it can read files outside the workspace
- [ ] Whether network is blocked in `workspace-write`
- [ ] User config and MCP servers are not inherited
- [ ] Event stream and structured output shape
- [ ] Current terms for automated use of the sign-in reviewed

## Blockers
Deferred by the owner on 2026-12-11 (Claude only for now). The install is also broken ([[Troubleshooting]]).

## Related Notes
- [[Codex-Integration]]
