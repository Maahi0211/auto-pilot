---
id: ADR-0001
status: accepted
date: 2026-12-11
tags: [autopilot, architecture, adr]
---

# ADR-0001 — Modular monorepo with a modular monolith backend

## Context
Four applications share schemas and are built by a very small team, running locally.

## Options Considered
Microservices; separate repositories; one monorepo with one backend service.

## Decision
One monorepo. One API process with domain modules. The runner is separate only because it must run where agents are signed in.

## Rationale
Atomic changes to shared contracts, one deployment, no distributed transactions.

## Consequences
Simple to run and change. Module boundaries must be enforced by review and import rules. Two toolchains (uv, pnpm) in one repository.

## Risks
Boundaries erode. Mitigation: dependency direction in [[System-Design]], checked in CI later.

## Related Documents
- [[Architecture-Index]]
