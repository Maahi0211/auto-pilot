---
title: Troubleshooting
updated: 2026-12-11
tags: [autopilot, development]
---

# Troubleshooting

## `codex: command not found` although `/opt/homebrew/bin/codex` exists

Observed 2026-12-11. The link points to `/opt/homebrew/Caskroom/codex/0.130.0/codex-aarch64-apple-darwin`, and that folder is empty. Cause unknown; the folder's modification time was that afternoon.

Likely fix (not yet tried): `brew reinstall --cask codex`, then `codex --version`.
