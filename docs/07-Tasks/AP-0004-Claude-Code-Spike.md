---
id: AP-0004
title: Verify Claude Code invocation and isolation
status: completed
priority: high
phase: M1
created: 2026-12-11
updated: 2026-12-11
dependencies: [AP-0001]
tags: [autopilot, task, spike, security]
---

# AP-0004 — Verify Claude Code invocation and isolation

## Objective
Evidence that the proposed profile works and confines the agent. Uses a small amount of subscription quota.

## Acceptance Criteria
Each answered with a recorded command and result, in a disposable directory with canary files:
- [x] `-p --restricted` works with subscription sign-in
- [x] No Bash or web tools available
- [x] No user or project MCP servers, hooks or plugins load
- [x] Whether `CLAUDE.md` in the workspace is read
- [x] Reads and writes outside the workspace fail, including via symlink
- [x] Edits succeed without prompts with `acceptEdits`
- [x] Shape of `stream-json` and `--json-schema` output
- [x] Behaviour on cancel and timeout
- [x] How a usage limit appears (document as unobserved if not hit)
- [x] ADR-0008 accepted or revised (evidence added; stays proposed until AP-0005 and AP-0007)

## Files Changed
Documentation only. The test script was temporary and is not part of the repository.

## Testing
Results table in [[Claude-Code-Integration]].

## Completion Notes
Usage-limit behaviour was not observed. Not tested: user-level `~/.claude/CLAUDE.md`, writes to `.git` or `.claude` inside the workspace, session resume.

## Related Notes
- [[Claude-Code-Integration]] · [[Security-Architecture]]
