---
title: CI Self-Healing and Feedback Resolution
status: not-implemented
updated: 2026-12-11
tags: [autopilot, feature, ci]
---

# CI Self-Healing and Feedback Resolution

M6.

1. Detect failed checks on an Auto-Pilot branch.
2. Fetch logs, truncate and redact; treat as untrusted.
3. Classify: code, flaky, or infrastructure. Only code failures get a fix attempt.
4. Repair, validate locally, push a new commit (never force).
5. After the attempt limit (default 2 per PR), comment and escalate.

Review comments are processed only from users with write access to the repository. If a human has pushed to the branch, stop and ask. Human-authored PRs are not modified unless explicitly requested.
