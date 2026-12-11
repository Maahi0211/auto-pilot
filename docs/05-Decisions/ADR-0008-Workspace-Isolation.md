---
id: ADR-0008
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr, security]
---

# ADR-0008 — Three isolation zones: agent, validation, publisher

## Context
Agents and repository code process untrusted text on a machine that holds credentials. In non-interactive mode Claude Code skips the workspace trust dialog, and a user's own settings and MCP connectors could otherwise be inherited. Its Bash sandbox does not cover file tools, MCP servers or hooks.

## Options Considered
1. Worktrees with the agent free to run commands.
2. Agent entirely inside a container (needs sign-in inside the container).
3. Agent on host with no shell, repository code in a container, publishing from a clean clone.

## Decision
Option 3, as described in ARCHITECTURE.md section 19. Independent clones replace worktrees.

## Rationale
Removes command execution from the agent where the CLI allows it, keeps sign-in untouched, and keeps push credentials away from anything the agent wrote.

## Consequences
The agent cannot run tests itself. Needs a container runtime. Codex does run commands, inside its own sandbox.

## Risks
Flag behaviour is unverified. Accept only after AP-0004, AP-0005 and AP-0007. Fallback: option 2.

## Related Documents
- [[Security-Architecture]]

## Evidence
2026-12-11: AP-0004 confirmed the Claude Code part of the agent zone ([[Claude-Code-Integration]]). Codex (AP-0005) and the validation container (AP-0007) are still untested, so this stays `proposed`.

2026-12-11: AP-0007 verified the container. Accepted for Claude Code; Codex stays disabled until AP-0005.

**Revision:** the workspace holds no `.git` (a bare `repo.git` sits beside it), and validation and publishing use the recorded git tree. This replaces the "independent clone plus patch to a clean clone" wording above.
