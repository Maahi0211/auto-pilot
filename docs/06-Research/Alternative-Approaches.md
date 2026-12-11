---
title: Alternative Approaches
updated: 2026-12-11
tags: [autopilot, research]
---

# Alternative Approaches

| Alternative | Why not now |
|---|---|
| CI-hosted agents (run the CLI in GitHub Actions) | Needs API keys or moving sign-in into CI; no central approvals |
| Temporal for orchestration | Another server to run |
| Agent given Jira and GitHub through MCP | Gives untrusted-input processing direct write access |
| One long agent session doing everything | No deterministic gates or recovery points |

No market comparison with existing products has been done. Worth doing before any public release.
