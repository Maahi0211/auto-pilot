---
title: Coding Standards
updated: 2026-12-11
tags: [autopilot, development]
---

# Coding Standards

## Python
Python 3.13, type hints everywhere, Ruff for lint and format, a type checker chosen in AP-0001, Pydantic at boundaries, no business logic in routes or CLI commands.

## TypeScript
Strict mode, ESLint and Prettier, generated API types, no `any` without a comment.

## Safety
- Subprocesses: argument lists, never `shell=True` with external data.
- Never log secrets, tokens or full environments.
- Validate every path stays inside its root after resolving symlinks.
- External writes need an idempotency key or existence check.

## General
Small modules, tests beside the behaviour they protect, no new dependency without a stated reason in the task document.
