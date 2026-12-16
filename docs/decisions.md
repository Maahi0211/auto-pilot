# Decisions

Short records of why Auto-Pilot is built this way. Newest first.

## 2026-12-16: Rewrite from scratch, kept simple

The first version (PostgreSQL, job leases, separate runner, LangGraph, Docker validation, approvals at each step) was hard to set up and change. The owner asked for a simple app with a fixed feature list. It was deleted and rewritten. The old code is in git history, up to the commit before this rewrite. Everything below replaces the old ADRs.

## Python backend, Next.js web app

This was the owner's choice. There is one Python package, which provides the API, CLI, MCP server and scheduler. The web app is the only JavaScript.

## SQLite and a JSON settings file

Nothing to install or run besides the app itself. There is one user and one machine.

## MCP for GitHub and Jira

The owner asked for MCP wherever it is available, instead of hand-written API calls.
- **GitHub:** GitHub's official remote MCP server, authenticated with a token. Nothing to install.
- **Jira:** Atlassian's official remote MCP server (`https://mcp.atlassian.com/v2/mcp`), signed in with OAuth in the browser. It replaced the community `mcp-atlassian` server (API token, started with `uvx`) at the owner's request, after Jira tickets didn't show with it. The MCP SDK does the OAuth work (discovery, client registration, PKCE, refresh); Auto-Pilot only stores the tokens and serves the callback page.
- **Git:** pushing code still uses git, because MCP has no push.

## Two Claude modes behind one interface

`llm.Brain` has two methods, `ask` and `code`.
- **Claude Code mode** runs `claude -p` in the clone.
- **API mode** runs a short tool loop with four file tools, on `claude-opus-5-5` by default. If the model declines a request, server-side fallback can hand it to another model.

Neither mode can run shell commands. That keeps issue text from turning into commands on your machine.

## The agent edits a local clone

This was the owner's choice for API mode, and Claude Code mode works the same way. It needs no hosted sandbox.

## Pull requests are opened ready for review; merging is the approval

The scheduled job opens PRs. "Approve & merge" in the app, or `autopilot approve` in the CLI, is the one place where Auto-Pilot merges. It only does so on your click or command.

## Listing your repositories uses GitHub's REST API

GitHub's MCP server has no tool that lists the repositories you can access; it only has search. So the sidebar's "All repositories" list makes one REST call, `GET /user/repos`, with the same token (`trackers.my_repos`, cached for 5 minutes). Everything else still goes through MCP.

## Pinned repositories

Every repository the token can see is shown, but only pinned ones are stored. Pinning is how you link a Jira project and pick which repositories the schedule works on.

## One run at a time

Runs share the repository clones. A single lock avoids two jobs changing one clone at once.

## Questions are read-only runs

A question about a repository gets its own run kind instead of being a task that happens to change nothing. It reads a clean copy of the default branch with read-only tools, so asking can never produce a branch or a PR. The type bar guesses with simple word rules rather than an extra Claude call; the CLI and MCP name the kind explicitly.

## Jira tickets are not tied to a repository

A ticket can be work for any repository, or for one that doesn't exist yet. So the Jira list shows tickets from all projects (a JQL setting), and you choose the repository when you start, or create a new one. Creating it goes through GitHub's MCP server, only on your click. A link between a Jira project and a repository is now just a default, and what lets the scheduled run take that project's tickets without asking.
