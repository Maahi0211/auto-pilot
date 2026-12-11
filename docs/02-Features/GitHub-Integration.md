---
title: GitHub Integration
status: partial
updated: 2026-12-11
tags: [autopilot, feature, github]
---

# GitHub Integration

> [!info] State on 2026-12-11
> Built: connect with a fine-grained token, push to `autopilot/…`, draft PR, poll merged or closed. Tested against a stand-in only. No checks, webhooks or GitHub App.

- Fine-grained token for selected repositories: contents and pull requests read/write, checks and commit statuses read. Verify the exact permission set when implementing.
- Branch: `autopilot/<jira-key>-<run-number>`.
- Publisher: commit the validated tree on the recorded base SHA in the run's `repo.git`, with hooks disabled, and push without force.
- If the branch or PR already exists for this run, reuse it.
- If the base branch moved, publish on the recorded base and note it; conflicts are left for a human.
- PRs are draft by default and list the Jira key, plan, validation results and review findings.
- Status by polling; webhooks in M6. GitHub App later.

Decision: [[ADR-0010-Integrations]].
