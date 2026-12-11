---
title: System Design
updated: 2026-12-11
tags: [autopilot, architecture]
---

# System Design

Diagrams: ARCHITECTURE.md sections 6 and 17. This note records the invariants every change must keep.

## Invariants

1. The API is the only writer of shared state.
2. The runner never connects to the database.
3. Provider credentials never leave the runner machine.
4. Nothing is published unless deterministic validation passed on the exact tree being published.
5. An approval applies to one content hash.
6. Every external side effect can be repeated safely.
7. Interfaces contain no business rules.
8. Policy can only be tightened further down (platform, organization, repository).

## Dependency direction

`contracts` ← `client` ← `cli`, `runner`
`contracts` ← `engine` ← `runner`
`contracts` ← `apps/api`

`cli` also imports `engine` for `ap doctor` (and later `ap runner start`).

The API must not import `engine`; the engine must not import the API.

Related: [[Architecture-Index]]
