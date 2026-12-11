---
title: Scheduled Automation
status: not-implemented
updated: 2026-12-11
tags: [autopilot, feature, automation]
---

# Scheduled Automation

M6. Rules hold a cron expression, IANA timezone, Jira filter, providers, per-run, per-day and concurrency limits, approval policy and owner.

- Pause, resume, disable, manual trigger.
- No runner available: jobs wait, with an expiry.
- No overlap; unique firing per scheduled time.
- Test daylight-saving transitions explicitly.
- Rules run on the owner's runner only.

> [!warning] Before enabling
> Re-check provider terms on unattended use of a personal subscription ([[Claude-Code-Integration]]).
