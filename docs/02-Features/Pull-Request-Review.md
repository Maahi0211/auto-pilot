---
title: Pull Request Review
status: not-implemented
updated: 2026-12-11
tags: [autopilot, feature, review]
---

# Pull Request Review

The in-run review is part of the MVP. Reviewing arbitrary PRs is M6.

Criteria: requirement and acceptance coverage, correctness, standards, regressions, missing tests, security, performance, unnecessary changes, maintainability.

Finding: `severity` (blocker, major, minor, info), `file`, `line`, `category`, `explanation`, `suggested_fix`.

- Fresh agent session with no access to the implementer's conversation; read-only.
- Only `blocker` and `major` block publishing.
- Human PRs are reviewed without executing their code.
- Posts as a comment review, never "approve". Does not replace human approval.
- One review per head SHA.
