---
title: ADR Index
updated: 2026-12-11
tags: [autopilot, architecture, adr, moc]
---

# ADR Index

`accepted` ADRs were decided under the architectural latitude you gave on 2026-12-11. You can overturn any of them during M0 review.

| ADR | Status | Changes the brief? |
|---|---|---|
| [[ADR-0001-Initial-Architecture]] Modular monorepo | accepted | no |
| [[ADR-0002-LangGraph-Orchestrator]] | accepted | no |
| [[ADR-0003-Coding-CLI-Execution]] | accepted | no |
| [[ADR-0004-Local-Runner]] | accepted | adds runner ownership |
| [[ADR-0005-Shared-Backend]] | accepted | no |
| [[ADR-0006-Persistence]] | accepted | **yes**: SQLite checkpoints |
| [[ADR-0007-Job-Coordination]] | accepted | **yes**: no Redis or Celery |
| [[ADR-0008-Workspace-Isolation]] | accepted (Claude) | **yes**: no agent shell, no `.git` in workspace |
| [[ADR-0009-Obsidian-Documentation]] | accepted | no |
| [[ADR-0010-Integrations]] | accepted | **yes**: REST and tokens, no `gh` or MCP |
| [[ADR-0011-Token-Custody]] | accepted | tokens encrypted in the API database |
