# Auto-Pilot

**Issues in, pull requests out.** Auto-Pilot reads your GitHub and Jira issues, lets Claude work on them in a clone of the repository, and opens a pull request. It can also review pull requests and run on a schedule. Nothing is merged until you approve it.

![Auto-Pilot](docs/screenshots/home.png)

## What it does

1. **Fetches issues** from GitHub and Jira through their MCP servers.
2. **Works on an issue.** Claude edits a fresh clone of the repository.
3. **Raises a pull request** on GitHub. For a GitHub issue, the PR body includes `Closes #N`.
4. **Reviews existing pull requests** and comments only if it finds real problems.
5. **Runs on a schedule.** At a time you choose, it picks issues that look clear and small and opens PRs for them. You approve and merge.
6. **Has two Claude modes:**
   - **Claude Code** uses the `claude` CLI you're already signed in to.
   - **API key** calls the Claude API.
7. **Takes free-text tasks** from the web app, the CLI, or Claude Code (through MCP).
8. **Answers questions about a repository.** Claude reads the code and replies; nothing is changed.

## Screenshots

| | |
|---|---|
| ![Type bar](docs/screenshots/type-bar.png) | ![Dark mode](docs/screenshots/home-dark.png) |
| **Type bar.** Type a task, a question, `owner/repo#12`, `PROJ-42` or `review #7`. | **Dark mode** follows your system. |
| ![Pull requests](docs/screenshots/pull-requests.png) | ![Schedule](docs/screenshots/schedule.png) |
| **Pull requests.** Review, or approve and merge. | **Schedule.** Pick a time and the number of issues per run. |
| ![Collapsed sidebar](docs/screenshots/collapsed.png) | ![Recent](docs/screenshots/recent.png) |
| ![Jira](docs/screenshots/jira.png) | |
| **Jira tickets.** Choose where the work goes, or create a new repository. | |
| **Collapsed sidebar.** Click the panel icon to shrink it; the app remembers. | **Recent.** Runs and answers, in a tab next to open issues. **Clear** removes finished ones. |

![Settings](docs/screenshots/settings.png)

*The screenshots use sample data from stand-in GitHub servers.*

## Setup

You need:
- Python 3.11+ with [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- git
- for Claude Code mode, [Claude Code](https://claude.com/claude-code), signed in

```bash
# 1. Backend (API, scheduler, CLI)
cd backend
uv sync
uv run autopilot serve          # http://127.0.0.1:8765

# 2. Web app (in a second terminal)
cd web
npm install
npm run build && npm start      # http://localhost:3000
```

Open http://localhost:3000. Then:

1. **Settings** (dock, gear icon):
   - Paste a GitHub [fine-grained token](https://github.com/settings/personal-access-tokens) with **Contents**, **Issues** and **Pull requests** set to read and write, for the repositories you want.
   - Choose **Claude Code** or **API key**. For API key, paste a key from the [Claude Console](https://platform.claude.com/), or leave the key empty if `ANTHROPIC_API_KEY` is set or you signed in with `ant auth login`.
   - Jira (optional): click **Connect Jira** and approve access in the Atlassian page that opens. Auto-Pilot uses [Atlassian's official MCP server](https://support.atlassian.com/atlassian-rovo-mcp-server/), so there is no API token to paste. The browser returns to `http://localhost:8765/api/jira/callback`, so the API must be running on port 8765.
2. **Pick a repository** in the sidebar. Once the token is saved, it lists every repository the token can see. **Pin** the ones the schedule should work on. Jira tickets have their own list (*Open issues → Jira*), not tied to a repository: **Work on it** asks which repository the work goes to, or creates a new one on GitHub. Optionally link a Jira project to a repository (the **+** next to *Pinned*) so it is the default, and so the schedule picks up that project's tickets.
3. **Type in the bar**, or click **Work on it** next to an issue.

Try it on a test repository first.

## CLI

The same features from a terminal. The CLI needs no running server.

```bash
cd backend
uv run autopilot login github                    # or: anthropic; `login jira` signs in in the browser
uv run autopilot repo add acme/shop --jira SHOP
uv run autopilot issues acme/shop
uv run autopilot work acme/shop#12               # or: SHOP-12
uv run autopilot jira                            # open Jira tickets
uv run autopilot work PLAT-21 --repo acme/status # or: --new-repo status-page
uv run autopilot task acme/shop "Show prices with two decimals"
uv run autopilot ask acme/shop "How does checkout work?"
uv run autopilot review acme/shop 7
uv run autopilot approve acme/shop 7             # merge (squash)
uv run autopilot autopilot                       # the scheduled job, now
uv run autopilot settings --mode api --schedule "0 9 * * 1-5" --enable-schedule
```

### Use it from Claude Code

Auto-Pilot is also an MCP server. Add it once:

```bash
claude mcp add autopilot -- uv --directory /path/to/auto-pilot/backend run autopilot mcp
```

Then ask Claude Code things like *"list the open issues in acme/shop and start work on the login bug"*. Its tools:
- `list_repos`
- `list_issues`
- `work_on_issue`
- `list_jira_tickets`
- `give_task`
- `ask_about_repo`
- `review_pull_request`
- `get_run`
- `recent_runs`

## Safety

- The agent can read and write files only inside the repository clone. It cannot run shell commands or touch `.git`.
- Issue text is treated as untrusted. On repositories where strangers can open issues, read each PR before you merge it.
- Tokens and keys are stored in `~/.autopilot/settings.json` and never sent to the browser.
- Auto-Pilot merges only when you press **Approve & merge** or run `autopilot approve`.

## More

- [How it works](docs/how-it-works.md): parts, flows, data
- [Code map](docs/code-map.md): every file and what it does
- [Decisions](docs/decisions.md): why it is built this way
- [Development](docs/development.md): tests and checks
