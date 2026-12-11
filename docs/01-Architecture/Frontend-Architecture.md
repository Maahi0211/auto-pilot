---
title: Frontend Architecture
updated: 2026-12-11
tags: [autopilot, architecture, frontend]
---

# Frontend Architecture

Supplements ARCHITECTURE.md section 11. Not implemented; starts in M5.

```text
apps/portal/
  app/          routes
  components/   ui (shadcn) and feature components
  hooks/        query hooks
  services/     generated API client and SSE
```

- Add `stores/` only if Zustand is needed.
- Dark and light themes from CSS variables.
- Visual direction: dense, keyboard friendly, engineering tool; no copied branding.
- Log viewer: escape and strip control sequences not needed for colour before writing to xterm.js.
- Markdown from tickets or agents is rendered without raw HTML.
- Every page handles loading, empty, error and "runner offline" states.

Related: [[Frontend-Portal]] · [[API-Design]]
