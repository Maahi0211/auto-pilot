---
title: Task Discovery and Eligibility
status: not-implemented
updated: 2026-12-11
tags: [autopilot, feature, discovery]
---

# Task Discovery and Eligibility

MVP: list, filter, show and manually select. Scoring is M6.

## Scoring design (proposed)

Score = deterministic signals + an agent assessment returned as structured output. Each point is traceable to a named factor.

| Factor | Source |
|---|---|
| Acceptance criteria present and testable | rules and agent |
| Reproduction steps for bugs | agent |
| Open blockers or dependencies | Jira links (hard disqualifier) |
| Repository mapped and baseline green | system (hard disqualifier) |
| Likely touches protected areas | agent (raises risk) |
| Estimated change size | agent |

Weights are undecided; calibrate against real run outcomes before enabling automatic execution. Analysis uses subscription quota, so analyse on demand and cache by ticket revision.
