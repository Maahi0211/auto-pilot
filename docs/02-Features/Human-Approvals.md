---
title: Human Approvals
status: partial
updated: 2026-12-11
tags: [autopilot, feature, approvals]
---

# Human Approvals

> [!info] State on 2026-12-11
> Plan and diff approvals work from CLI and portal, bound to a content hash and audited. Expiry is not built.


| Gate | When | MVP default |
|---|---|---|
| Plan | after planning | always |
| Diff | final diff hits a sensitive rule | on |
| Merge | always, in GitHub | Auto-Pilot has no merge code |

Sensitive rules: high risk, protected files, dependency changes, database migrations, security-related paths.

Actions: approve, reject, request revision (with a comment), cancel. Available in CLI and portal. Decisions are tied to a content hash, audited and idempotent. Pending approvals expire after 7 days by default, which cancels the run.
