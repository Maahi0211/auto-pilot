---
title: Scope and MVP
updated: 2026-12-11
tags: [autopilot, project, mvp]
---

# Scope and MVP

## In the MVP

One organization, one user, one runner, concurrency 1, trusted repositories, manual task selection, Claude Code and Codex, plan approval, draft PRs, Jira comment and transition, CLI plus a minimal portal.

## Not in the MVP

Scheduling, PR review of human PRs, CI repair, feedback resolution, eligibility scoring, analytics, webhooks, multiple runners.

## Never (without a new decision)

Automatic merge, pushing to protected branches, permission-bypass flags, sharing one subscription between users.

## MVP acceptance criteria

- [x] Control plane starts with one command and the runner with another.
- [x] `ap doctor` reports each provider's install and sign-in state, and works with only one installed.
- [ ] `ap run PROJ-101 --agent claude` yields a draft PR on a sandbox repository. *(Passes with real Claude and Docker against a stand-in GitHub. Needs one run on a real repository.)*
- [ ] `ap run PROJ-101 --agent codex` does the same. *(Deferred by the owner on 2026-12-11; not required until Codex work resumes.)*
- [x] The same run can be started from the portal.
- [x] Runs started in either interface appear in both, with live logs.
- [x] A plan approval pauses the run, frees the runner, and resumes correctly.
- [x] Failing validation never produces a PR.
- [x] Review findings are recorded; blocking findings prevent publishing.
- [ ] Jira receives one comment and the mapped status; it is not set to Done. *(Passes against a stand-in Jira. Needs one run on real Jira.)*
- [x] A second run for an active issue is refused.
- [x] Killing the runner mid-run leads to resume or clean failure, with no duplicate PR.
- [x] Cancel stops the agent process tree.
- [x] A test proves a run cannot write outside its workspace.

Related: [[Roadmap]] · [[Milestones]]
