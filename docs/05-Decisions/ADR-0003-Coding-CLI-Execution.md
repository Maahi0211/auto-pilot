---
id: ADR-0003
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0003 — Run coding CLIs instead of calling LLM APIs

## Context
No API keys; authenticated Claude Code and Codex are available.

## Options Considered
Direct APIs; vendor SDKs; non-interactive CLIs.

## Decision
Subprocess adapters around the unmodified CLIs behind one provider interface. Claude Code is built first because it is the one currently working.

## Rationale
Meets the constraints and leaves room for API providers.

## Consequences
Output parsing and flags depend on CLI versions. Usage limits are shared with interactive work. Only individual use of one's own sign-in is supported.

## Risks
Terms or billing change (a change for `claude -p` billing was announced then paused in 2026). Mitigation: provider abstraction, re-check before automation.

## Related Documents
- [[Claude-Code-Integration]]
- [[Codex-Integration]]
