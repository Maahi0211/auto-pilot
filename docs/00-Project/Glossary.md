---
title: Glossary
updated: 2026-12-11
tags: [autopilot, project]
---

# Glossary

| Term | Meaning |
|---|---|
| Task | Auto-Pilot's record of a Jira issue |
| Run | One execution attempt for a task |
| Step | One graph node execution within a run |
| Job | A queued unit of work a runner leases (start or resume) |
| Lease | Time-limited exclusive claim on a job |
| Lease epoch | Counter that rejects writes from a stale lease holder |
| Runner | Daemon on the machine where agents are signed in |
| Engine | Library with graphs, providers, validation and publishing |
| Provider | Adapter around one coding agent |
| Workspace | Disposable clone the agent works in |
| Publisher | Trusted step that pushes from a clean clone |
| Baseline | Validation results before the agent changes anything |
| Automation rule | Cron schedule plus filters and limits |
| Outbox | Table of external writes to deliver exactly once in effect |
