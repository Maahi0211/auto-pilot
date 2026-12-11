---
title: Architecture Index
updated: 2026-12-11
tags: [autopilot, architecture, moc]
---

# Architecture Index

The canonical document is [ARCHITECTURE.md](../../ARCHITECTURE.md), at the repository root. It sits outside this vault, so Obsidian may not open that link; open the file in your editor.

**Status:** early M1; see the status line in ARCHITECTURE.md and [[Code-Map]].

## Summary

- Modular monolith API (FastAPI + PostgreSQL), also the job queue and scheduler.
- Runner on the host connects outbound, runs LangGraph, keeps checkpoints in SQLite.
- Agents work in disposable clones; repository code is validated in containers; a separate publisher pushes from a clean clone.
- CLI and portal are thin clients of one API.

## Supplementary notes

[[System-Design]] · [[Backend-Architecture]] · [[Frontend-Architecture]] · [[CLI-Architecture]] · [[Runner-Architecture]] · [[LangGraph-Architecture]] · [[Database-Design]] · [[API-Design]] · [[Security-Architecture]] · [[Deployment-Architecture]]

Decisions: [[ADR-Index]]
