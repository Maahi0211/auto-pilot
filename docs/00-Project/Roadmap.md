---
title: Roadmap
updated: 2026-12-11
tags: [autopilot, project, roadmap]
---

# Roadmap

Milestones are ordered so that a thin end-to-end path exists as early as possible. No dates are estimated yet. Task detail is in [[Backlog]].

```mermaid
flowchart LR
    M0[M0 Design] --> M1[M1 Foundation and spikes]
    M1 --> M2[M2 Execution core]
    M2 --> M3[M3 Control plane and runner]
    M3 --> M4[M4 Integrations and CLI]
    M4 --> M5[M5 Minimal portal - MVP]
    M5 --> M6[M6 Intelligent automation]
    M6 --> M7[M7 Reliability and release]
```

| Milestone | Outcome you can demonstrate | Briefed phase |
|---|---|---|
| M0 | Approved design | 0 |
| M1 | Tooling green; provider and sandbox behaviour verified | 1 |
| M2 | A local script turns a text task into a validated diff on a fixture repository | 2 |
| M3 | A queued run executes on the runner with approvals and live events | 3 |
| M4 | `ap run PROJ-101` opens a draft PR and updates Jira | 4, 5 |
| M5 | Same from the portal; MVP criteria in [[Scope]] met | 6 (core pages) |
| M6 | Schedules, scoring, PR review, CI repair, remaining pages | 7 |
| M7 | Security review, recovery tests, packaging | 8 |

Differences from the briefed phases: provider and sandbox spikes come first because the security design rests on them; the portal's Next.js setup moves from foundation to M5; the CLI grows alongside the API instead of after the integrations.

Related: [[Milestones]] · [[Dashboard]]
