# How it works

```
 Web app (Next.js)  ─┐
 CLI (autopilot ...) ─┼─▶ jobs ─▶ trackers ─▶ MCP ─▶ GitHub / Jira
 Claude Code (MCP)  ─┘     │
                           ├─▶ git_ops ─▶ clone in ~/.autopilot/workspaces
                           └─▶ llm ─▶ Claude Code CLI  or  Claude API
```

All three front ends call the same `jobs` module. Every job is a **run**. Runs are stored in SQLite with a log, so the web app, CLI and Claude Code all see the same history. One run executes at a time.

## Flows

**Issue to PR** (`work`):
1. Read the issue over MCP (GitHub `issue_read`, or Jira `jira_get_issue`).
2. Clone or refresh the repository, reset it to the default branch, and create branch `autopilot/<run>-<slug>`.
3. Claude edits files, in one of two modes:
   - **Claude Code:** `claude -p`, limited to Read, Edit, Write, Glob and Grep.
   - **API:** a tool loop with `list_files`, `read_file`, `write_file` and `search`.
4. Commit, push, and open the pull request with MCP `create_pull_request`. For GitHub issues the body includes `Closes #N`.
5. Comment on the issue with the PR link.

If Claude changes nothing, the run fails, no PR is opened, and Claude's reply is shown in the log.

If GitHub refuses the push (403), the token can read the repository but not write to it: give it Contents read and write for that repository.

**Task to PR** (`task`): same as above, but your text replaces the issue.

**Question** (`question`): refresh the clone on the default branch (no new branch) and let Claude read it with read-only tools (Claude Code: `Read`, `Glob`, `Grep`; API mode: no `write_file`). The answer is stored as the run's result and shown in the app. No PR.

The type bar decides between a task and a question with `jobs.is_question`: text that ends with `?` or starts with a word like *what*, *how*, *why*, *explain* or *tell* is a question. Text that starts with *can*, *could*, *would*, *will* or *please* is a request, so a task. In the CLI and over MCP, you choose explicitly (`autopilot ask`, `ask_about_repo`).

**Review** (`review`): read the PR and its diff over MCP. Claude returns JSON findings. If there are any, Auto-Pilot posts one comment on the PR.

**Scheduled run** (`autopilot`): collect the open issues of every pinned repository. Claude picks at most *N* that are clear and small, and each one goes through *Issue to PR*. Only refs that really exist are accepted. You merge in the app or with `autopilot approve`.

## Data

Everything lives in `~/.autopilot` (or `$AUTOPILOT_HOME`):

| Path | What |
|---|---|
| `settings.json` | Mode, model, GitHub token, API key, schedule (file mode 600) |
| `atlassian.json` | Jira sign-in: OAuth tokens, the registered client, your Jira site (file mode 600). Disconnect deletes it |
| `autopilot.db` | Tables `repo` (pinned repositories) and `run` |
| `workspaces/owner__name/` | One clone per repository |

The GitHub token is passed to git as a per-command header. It is never written into `.git/config`.

## Issue refs

- GitHub: `owner/name#12`
- Jira: `PROJ-12`. A ticket is not tied to a repository. You choose one when you start the work (web app: **Work on it**; CLI: `--repo` or `--new-repo`; MCP: `repo`). If you don't, the repository linked to project `PROJ` is used; with neither, the run fails and asks you to choose.

The Jira list shows the tickets matching the `jira_jql` setting (default: everything not done, newest first, up to 50). **New repository** creates it on GitHub through MCP (`create_repository`, with a README so there is a branch to start from), pins it, and starts the work there. The scheduled run only takes Jira tickets from projects linked to a pinned repository, because it can't ask you where they go.
