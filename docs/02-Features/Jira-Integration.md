---
title: Jira Integration
status: partial
updated: 2026-12-11
tags: [autopilot, feature, jira]
---

# Jira Integration

> [!info] State on 2026-12-11
> Built: connect with API token, sync open issues of mapped projects, one comment and a status change after a PR. Tested against a stand-in only. No sprint, assignee or type filters; no webhooks.

- Auth: email + API token (Cloud). Stored encrypted by the API.
- Search: `/rest/api/3/search/jql`, `nextPageToken` paging. Filters: project, sprint, priority, status, assignee, type.
- Convert description and comments from Atlassian Document Format to Markdown.
- Acceptance criteria: a configurable custom field, else a heading in the description. If neither exists, flag it.
- Dependencies and blockers from issue links.
- Repository mapping: repository declares `jira_project_key`; if several match, the user chooses.
- Writes: one comment per run (marked for dedupe) and a mapped transition. Never Done on PR creation.
- Handle rate limits using `Retry-After`.

Open: Cloud or Data Center (Q-2 in [[Requirements]]). Decision: [[ADR-0010-Integrations]].
