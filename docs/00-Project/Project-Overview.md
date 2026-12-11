---
title: Project Overview
updated: 2026-12-11
tags: [autopilot, project]
---

# Project Overview

Auto-Pilot is an orchestration and management layer around existing coding agents. It integrates with Jira (what to do) and GitHub (where the result goes).

| Part | Role |
|---|---|
| API | Control plane: state, policy, approvals, scheduling, Jira |
| Runner | Executes workflows on a machine where an agent is signed in |
| CLI (`ap`) | Developer interface |
| Portal | Web control center |

Principle: bring your own coding agent; Auto-Pilot manages the workflow.

Related: [[Vision-and-Goals]] · [[Scope]] · [[Architecture-Index]] · [[Home]]
