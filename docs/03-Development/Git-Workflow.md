---
title: Git Workflow
updated: 2026-12-11
tags: [autopilot, development, git]
---

# Git Workflow

Initialized on `main` by AP-0001. **No commits yet**; committing needs the owner's say-so.

- Default branch `main`; one branch per task: `task/AP-0001-short-name`.
- Commit messages start with the task ID.
- Agents commit or push only with explicit authorization.
- `.gitignore` must cover `.env`, virtualenvs, `node_modules`, `.claude/settings.local.json`, `docs/.obsidian/workspace*.json`.

`autopilot/` branches are reserved for the product's own output in target repositories.
