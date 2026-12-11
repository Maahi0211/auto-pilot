---
title: Technical Debt
updated: 2026-12-11
tags: [autopilot, progress]
---

# Technical Debt

These shortcuts are designed in deliberately and should be revisited:

| ID | Shortcut | Revisit when |
|---|---|---|
| TD-1 | Agent runs on the host, not in a container | untrusted repositories are wanted |
| TD-2 | Checkpoints local to one runner | runs must move between runners |
| TD-3 | No row-level security | second organization |
| TD-4 | Polling instead of webhooks | M6 |
| TD-5 | Personal tokens instead of GitHub App and Jira OAuth | team use |

Also: Mermaid diagrams written in M0 have not been rendered to check syntax.

## Code
| ID | Item | Revisit when |
|---|---|---|
| TD-6 | A child that starts its own session survives the process-group kill | OS-level isolation |
| TD-7 | Codex sign-in probe unverified | AP-0005 |
| TD-8 | Dependencies added by a change are not installed | M4 |
| TD-9 | No disk limit on the validation copy | M7 |
| TD-10 | Real usage-limit and signed-out output not observed | when first seen |
| TD-11 | Setup has unrestricted network | M7 |
| TD-12 | ~~artifacts not redacted~~ resolved: redacted before upload (local copies are not) | done |
| TD-13 | Checkpoint state schema is not versioned | before the first upgrade with runs in flight |
| TD-14 | Tokens decryptable by anyone with this user's files ([[ADR-0011-Token-Custody]]) | team or hosted use |
| TD-15 | Old run workspaces are never deleted | M7 |
| TD-16 | Events, artifacts, audit rows and expired tokens are kept forever | M7 |
| TD-17 | No ESLint or unit tests for the portal; one browser flow only | M7 |
| TD-18 | Password cannot be changed or recovered from the UI | before others use it |
| TD-19 | Events are re-read from disk on each upload | long runs feel slow |
| TD-20 | API serves plain HTTP; it is safe only because it binds to this machine | any remote access |

