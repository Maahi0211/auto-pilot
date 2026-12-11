---
title: LangGraph Research
updated: 2026-12-11
tags: [autopilot, research, langgraph]
---

# LangGraph Research

From [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts):

- On resume the whole node restarts; code before `interrupt()` runs again.
- Side effects before an interrupt should be idempotent, or move to another node.
- Do not wrap `interrupt()` in a bare `try/except`.
- Multiple interrupts match by order; keep it deterministic.
- Resume uses the same thread ID.

## Verified in AP-0015
`langgraph` 1.3.2 with `langgraph-checkpoint-sqlite` 3.2.0. A SIGKILL during a node resumes at that node without repeating finished ones (tested). State schema evolution is still unaddressed.
