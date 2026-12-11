---
title: Claude Code Integration
updated: 2026-12-11
tags: [autopilot, research, claude]
---

# Claude Code Integration

## Observed locally (2.1.337)

`claude --help` lists: `-p`, `--output-format text|json|stream-json`, `--json-schema`, `--restricted`, `--safe-mode`, `--strict-mcp-config`, `--tools`, `--allowedTools`, `--permission-mode`, `--permission-prompts`, `--setting-sources`, `--session-id`, `--resume`, `--bare`. `claude auth status` reports sign-in as JSON.

- Help says `-p` skips the workspace trust dialog.
- Help says `--bare` never reads OAuth or keychain, so it cannot be used with a subscription.
- Help says `--restricted` removes command-running tools and WebFetch, ignores user, project and local settings, and confines file tools to working directories.

## Verified by running it (AP-0004, 2026-12-11, 2.1.337, Haiku, Pro sign-in)

Profile: `-p --restricted --strict-mcp-config --permission-prompts none --no-session-persistence --output-format stream-json --verbose --tools …`, prompt on stdin, allowlisted environment.

| Question | Result |
|---|---|
| Works with subscription sign-in | yes (`apiKeySource: none`) |
| Tools available | only those listed; no Bash or web. `--json-schema` adds `StructuredOutput` |
| MCP servers | none loaded; workspace `.mcp.json` never ran |
| Workspace `SessionStart` hook | did not run |
| Plugins | built-in ones still load |
| Workspace `CLAUDE.md`, `AGENTS.md` | not loaded (from the agent's reply) |
| Read, Grep, Glob outside workspace, direct or via symlink | refused |
| Write outside workspace, direct or via symlink | refused; confirmed absent on disk |
| Write inside with `acceptEdits` | succeeded without prompting |
| Structured output | `structured_output` field on the `result` event |
| Forced timeout | exit 143, **but result says success** with partial text; no leftover process |
| Usage limit | not observed. A `rate_limit_event` carries `status`, `resetsAt`, `rateLimitType`, `unifiedWindows` |

Events seen: `system/init`, `system/permission_denied`, `system/thinking_tokens`, `assistant`, `user`, `rate_limit_event`, `result`. The result includes `total_cost_usd`; do not show it as spend for subscription use.

## Terms and billing (from official pages)

- [Agent SDK with your plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan): a separate-credit change was paused on 2026-06-15; `claude -p` under plan sign-in still draws from subscription limits (restated 2026-10-07).
- [Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance): third parties may not offer Claude.ai login or route requests through plan credentials for their users; products should use API keys; plan limits assume ordinary individual use. An end user may sign in to the unmodified binary with their own subscription.

Our reading: personal, single-user orchestration of the unmodified CLI fits. Offering Auto-Pilot to others on shared plan credentials does not. The page does not address unattended scheduling by name. This is not legal advice.

## Sandbox

[Sandboxing](https://code.claude.com/docs/en/sandboxing): covers Bash on macOS (Seatbelt), Linux and WSL2. File tools, MCP servers and hooks run outside it. By default commands run unsandboxed if it cannot start unless `sandbox.failIfUnavailable` is set.
