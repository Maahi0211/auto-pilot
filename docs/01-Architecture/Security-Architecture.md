---
title: Security Architecture
updated: 2026-12-11
tags: [autopilot, architecture, security]
---

# Security Architecture

Threat model and zones: ARCHITECTURE.md sections 19 and 20. Agent and validation zones are verified for Claude Code; the publisher is not built.

## Trusted-deployment assumption

The MVP assumes: you own the machine, you trust the authors of the repositories and Jira projects, and the control plane is reachable only on localhost. Breaking any of these needs a new security review.

## To prove before relying on it

- [x] Claude restricted mode works with subscription sign-in (AP-0004)
- [x] It loads no user or project MCP servers or hooks (AP-0004)
- [x] Repository `CLAUDE.md` is not read in that mode (AP-0004)
- [x] File tools cannot reach outside the workspace, including through symlinks (AP-0004)
- [ ] Codex sandbox write, read and network limits (AP-0005)
- [x] Validation container has no host credentials or network (AP-0007)

## Default protected paths

`.github/**`, `autopilot.yaml`, `CLAUDE.md`, `AGENTS.md`, `.claude/**`, `.codex/**`, lockfiles and dependency manifests, migration folders, plus repository additions. Changes require diff approval.

## Forbidden changes

Symlinks pointing outside the repository, `.git` contents, detected secrets.

Related: [[ADR-0008-Workspace-Isolation]]
