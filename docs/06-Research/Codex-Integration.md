---
title: Codex Integration
updated: 2026-12-11
tags: [autopilot, research, codex]
---

# Codex Integration

**Nothing verified locally**: the install is broken ([[Troubleshooting]]).

## From documentation

[Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode) and [CLI commands](https://learn.chatgpt.com/docs/developer-commands?surface=cli):

- `codex exec` with `--json` (JSON Lines), `--output-schema`, `-o`, `--ephemeral`, `resume`.
- `--sandbox read-only | workspace-write | danger-full-access`. The two pages describe the default differently, so always pass it.
- `--ignore-user-config`, `--ignore-rules`.
- Saved CLI sign-in is reused. API keys are recommended for CI; ChatGPT-managed sign-in is described as an advanced option on trusted runners.

## Unknown

Whether `workspace-write` blocks network by default; how far reads are restricted; how usage limits are reported. Answer in [[AP-0005-Codex-Spike]]. Current OpenAI terms for automated use of a ChatGPT sign-in have not been reviewed.
