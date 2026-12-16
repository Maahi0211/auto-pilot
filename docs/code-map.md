# Code map

Every file of the project and what it is for. Keep this up to date when code changes.

## Backend (`backend/`)

| File | What it does | Tested in |
|---|---|---|
| `pyproject.toml` | Python package `autopilot`, its dependencies and the `autopilot` command | – |
| `autopilot/config.py` | Settings in `settings.json` (including `jira_jql`, which tickets the Jira list shows). Environment fallback (`GITHUB_TOKEN`, `ANTHROPIC_API_KEY`, `JIRA_*`). `public()` masks secrets | `test_units.py` |
| `autopilot/store.py` | SQLite tables `repo` and `run`; run logs. `clear_runs` deletes finished runs | all tests |
| `autopilot/mcp_tools.py` | MCP client: GitHub's remote MCP server over HTTP with the token; `jira()` hands over to `atlassian.py`. `_decode` turns any tool-result shape into data |
| `autopilot/atlassian.py` | Jira through Atlassian's official remote MCP server. OAuth sign-in (`start_login` / `finish_login`), tokens in `atlassian.json` (refreshed when expired), the site's `cloudId` added to every call, `browse_url` for ticket links | `test_units.py` (token storage, not connected). The real sign-in was checked by hand up to Atlassian's approval page | `test_flows.py`, `test_units.py` |
| `autopilot/trackers.py` | `Issue`, issue refs, `list_issues`, `get_issue`, `comment` for GitHub and Jira. `jira_issues` lists open Jira tickets (not tied to a repository; `repo` is the linked one, if any). `create_repo` creates a GitHub repository through MCP. `my_repos` lists every repository the token can see (GitHub REST `/user/repos`, cached 5 minutes) | `test_flows.py`, `test_units.py` |
| `autopilot/llm.py` | The two modes: `ClaudeCodeBrain` (the `claude` CLI) and `ApiBrain` (Claude API tool loop). Each has `ask`, `code` (edits) and `explore` (read-only answer). `FileTools` keeps the API agent inside the repository; `read_only` refuses writes | `test_units.py` (file tools). The real Claude calls are not tested |
| `autopilot/git_ops.py` | Clone or refresh (on a new branch or detached), commit, push with a per-command token header. A 403 becomes a plain "the token cannot write to this repository" error | `test_flows.py` |
| `autopilot/jobs.py` | Runs and the background worker. Jobs: `work_on_issue`, `work_on_task`, `answer_question` (read-only), `review_pr`, `autopilot` (scheduled pick), `merge_pr`. Also `pull_requests`, and `is_question` (type bar: question or task) | `test_flows.py` |
| `autopilot/scheduler.py` | APScheduler cron job that starts the `autopilot` job | `test_units.py` (scheduling via settings) |
| `autopilot/server.py` | FastAPI app on 127.0.0.1:8765 for the web app. `GET /api/github/repos` lists the token's repositories. `DELETE /api/runs` clears finished runs. `POST`/`DELETE /api/jira/connect` and `GET /api/jira/callback` (Atlassian sign-in), `GET /api/jira/issues`, `POST /api/github/repos` (create), and `POST /api/issues/{ref}/work` takes an optional `repo` | `test_units.py` |
| `autopilot/cli.py` | `autopilot` CLI (Typer), including `ask`, `jira`, `login jira` (browser sign-in with a short-lived callback listener), and `work --repo / --new-repo` | manual (`--help`) |
| `autopilot/mcp_server.py` | Auto-Pilot as an MCP server for Claude Code (`autopilot mcp`), including `ask_about_repo`, `list_jira_tickets`, and `work_on_issue(ref, repo)` | `test_units.py` |
| `tests/conftest.py` | Temporary data folder, local git remote, fake GitHub MCP server, scripted agent | – |
| `tests/fake_github_mcp.py` | Stand-in GitHub MCP server with the tool names we call | – |
| `tests/test_flows.py` | Issue → PR, task → PR, no-change, review, scheduled pick, merge, bad refs, Jira not connected, a Jira ticket in the repository you choose, questions, PR list | – |
| `tests/test_units.py` | Settings masking, file-tool confinement, result shapes, HTTP API, our MCP server | – |

## Web app (`web/`)

| File | What it does |
|---|---|
| `package.json`, `next.config.ts`, `tsconfig.json`, `postcss.config.mjs` | Next.js 15, Tailwind 4, Framer Motion, lucide icons. `/api/*` is proxied to the backend |
| `app/globals.css` | Apple-style colors (light and dark), the `glass` and `glass-strong` surfaces, form fields |
| `app/layout.tsx` | Page shell and fonts |
| `app/page.tsx` | The screen: state, polling, the type bar's logic (`review #N`, issue ref, or task). Loads your GitHub repositories (`/api/github/repos`) and keeps the sidebar's collapsed state in `localStorage`. Switches to the Recent tab when you start a run. Loads Jira tickets (`/api/jira/issues`) once Jira is connected; creates a repository for a ticket (`POST /api/github/repos`) |
| `components/Sidebar.tsx` | Repositories on the left: all repos from your GitHub token, plus pinned ones (Jira link, used by the schedule). Search, pin, unpin, reload. Collapses to a narrow column of initials; `SIDEBAR` holds both widths |
| `components/CommandBar.tsx` | The type bar in the middle, with rotating hints |
| `components/Feed.tsx` | `Tabs` (Open issues / Recent, sliding pill), `IssueList` (GitHub / Jira switch with counts; GitHub issues of the selected repository, Jira tickets from all projects), `ChooseRepo` (for a Jira ticket: an existing repository or a new one), `RecentList` and `RunCard` (expandable log; question runs open to show the answer), `ClearButton` (removes finished runs after a confirm) |
| `components/Markdown.tsx` | Small Markdown renderer for answers (headings, lists, code, bold), text only, no HTML |
| `components/Dock.tsx` | macOS-style dock for the tools, centered on the main area: `inset` is the sidebar width, so it follows the sidebar when it collapses. Equal padding |
| `components/Panels.tsx` | Sheets: Pull requests (review, approve and merge), Activity, Schedule, Settings. `JiraConnect` opens the Atlassian sign-in in a new tab and waits until the backend reports the connection |
| `lib/api.ts` | Types and `api()` fetch helper |

## Docs

| File | What |
|---|---|
| `README.md` | What it is, screenshots, setup, CLI, safety |
| `docs/how-it-works.md` | Parts, flows, data |
| `docs/decisions.md` | Why it is built this way |
| `docs/development.md` | How to test and check |
| `docs/screenshots/` | Images for the README (sample data) |
