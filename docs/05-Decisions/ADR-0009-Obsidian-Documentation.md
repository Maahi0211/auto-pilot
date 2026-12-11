---
id: ADR-0009
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr, documentation]
---

# ADR-0009 — Documentation as an Obsidian-compatible vault

## Context
People and coding agents need persistent, versioned project knowledge.

## Options Considered
Hosted wiki; plain Markdown; Obsidian-compatible Markdown in the repository.

## Decision
`docs/` is a vault. `ARCHITECTURE.md` at the root is canonical.

## Rationale
Versioned with code, readable by agents, no plugin or service needed.

## Consequences
Wiki links do not render on GitHub; entry points also carry relative links. The root document is outside the vault.

## Risks
Documentation drifts: updates are part of done, and task documents own status.

## Related Documents
- [[Architecture-Index]]
