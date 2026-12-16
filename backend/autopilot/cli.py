"""The `autopilot` command. Works on its own; no server needed (except `serve`)."""

import json
from typing import Annotated

import typer

from autopilot import config, jobs, store, trackers

app = typer.Typer(no_args_is_help=True, help="Turn GitHub and Jira issues into pull requests.")
repo_app = typer.Typer(no_args_is_help=True, help="Repositories Auto-Pilot works on.")
app.add_typer(repo_app, name="repo")


def _follow(run_id: int) -> None:
    typer.echo(f"Run {run_id}")
    run = jobs.wait(run_id, on_log=lambda text: typer.echo(text, nl=False))
    if run["status"] == "failed":
        raise typer.Exit(1)


@app.command()
def serve() -> None:
    """Start the API (and the scheduler) for the web app on http://127.0.0.1:8765."""
    from autopilot.server import main

    main()


@app.command()
def mcp() -> None:
    """Run as an MCP server, so Claude Code can use Auto-Pilot (`claude mcp add`)."""
    from autopilot.mcp_server import server

    server.run()


@repo_app.command("add")
def repo_add(
    name: Annotated[str, typer.Argument(help="owner/name on GitHub")],
    jira: Annotated[str, typer.Option(help="Jira project key whose issues go here")] = "",
) -> None:
    store.add_repo(name, jira)
    typer.echo(f"Added {name}" + (f" (Jira {jira.upper()})" if jira else ""))


@repo_app.command("list")
def repo_list() -> None:
    for r in store.repos():
        typer.echo(r["name"] + (f"  Jira {r['jira_project']}" if r["jira_project"] else ""))


@repo_app.command("remove")
def repo_remove(name: str) -> None:
    store.remove_repo(name)
    typer.echo(f"Removed {name}")


@app.command()
def issues(repo: Annotated[str, typer.Argument(help="owner/name")]) -> None:
    """Open GitHub and Jira issues of a repository."""
    for issue in trackers.list_issues(repo):
        typer.echo(f"{issue.ref:30} {issue.title}")


@app.command()
def work(
    ref: Annotated[str, typer.Argument(help="owner/name#12 or PROJ-12")],
    repo: Annotated[str, typer.Option(help="For a Jira ticket: the repository (owner/name)")] = "",
    new_repo: Annotated[str, typer.Option(help="For a Jira ticket: create this repository first")] = "",
    public: Annotated[bool, typer.Option(help="Make the new repository public")] = False,
) -> None:
    """Work on an issue and open a pull request."""
    if new_repo:
        repo = trackers.create_repo(new_repo, private=not public)
        store.add_repo(repo)
        typer.echo(f"Created {repo}")
    _follow(jobs.start("issue", repo, ref))


@app.command()
def jira() -> None:
    """Open Jira tickets (the `jira_jql` setting), and the repository linked to each, if any."""
    for issue in trackers.jira_issues():
        typer.echo(f"{issue.ref:12} {issue.title}" + (f"  → {issue.repo}" if issue.repo else ""))


@app.command()
def task(
    repo: Annotated[str, typer.Argument(help="owner/name")],
    text: Annotated[str, typer.Argument(help="What to do, in plain words")],
) -> None:
    """Give the agent any task on a repository; it opens a pull request."""
    _follow(jobs.start("task", repo, text))


@app.command()
def ask(
    repo: Annotated[str, typer.Argument(help="owner/name")],
    question: Annotated[str, typer.Argument(help="Anything about the code")],
) -> None:
    """Ask Claude about a repository. It reads the code and answers; nothing is changed."""
    run_id = jobs.start("question", repo, question)
    _follow(run_id)
    typer.echo("\n" + (store.get_run(run_id) or {}).get("result", ""))


@app.command()
def review(repo: str, number: int) -> None:
    """Review a pull request and comment if there are problems."""
    _follow(jobs.start("review", repo, str(number)))


@app.command()
def prs(repo: str) -> None:
    """Open pull requests of a repository."""
    for pr in jobs.pull_requests(repo):
        mark = "  (Auto-Pilot)" if pr["by_autopilot"] else ""
        typer.echo(f"#{pr['number']:<6} {pr['title']}{mark}")


@app.command()
def approve(repo: str, number: int) -> None:
    """Approve a pull request: merge it (squash)."""
    _follow(jobs.start("merge", repo, str(number)))


@app.command()
def autopilot() -> None:
    """Run the scheduled job now: pick doable issues and open pull requests."""
    _follow(jobs.start("autopilot"))


@app.command()
def runs(limit: int = 20) -> None:
    """Recent runs."""
    for r in store.runs(limit):
        typer.echo(
            f"{r['id']:>4}  {r['status']:8} {r['kind']:9} {r['repo'] or '-':25} "
            f"{r['target'][:40]}  {r['pr_url']}"
        )


@app.command()
def settings(
    mode: Annotated[str | None, typer.Option(help="claude_code or api")] = None,
    model: Annotated[str | None, typer.Option(help="Model for api mode")] = None,
    schedule: Annotated[str | None, typer.Option(help="Cron, e.g. '0 9 * * 1-5'")] = None,
    enable_schedule: Annotated[bool | None, typer.Option("--enable-schedule/--disable-schedule")] = None,
    max_issues: Annotated[int | None, typer.Option(help="Issues per scheduled run")] = None,
) -> None:
    """Show or change settings. Tokens: use `autopilot login` or the web app."""
    changes = {
        k: v
        for k, v in {
            "mode": mode,
            "model": model,
            "schedule_cron": schedule,
            "schedule_enabled": enable_schedule,
            "schedule_max_issues": max_issues,
        }.items()
        if v is not None
    }
    if changes:
        config.save(changes)
    typer.echo(json.dumps(config.public(), indent=2))


def _jira_login() -> None:
    """Sign in to Atlassian: open the browser and wait for it to come back to REDIRECT_URI."""
    import html
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlparse

    from autopilot import atlassian

    outcome: list[str] = []

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urlparse(self.path)
            if url.path != urlparse(atlassian.REDIRECT_URI).path:
                self.send_response(404)
                self.end_headers()
                return
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            error = (
                q.get("error_description")
                or q.get("error")
                or atlassian.finish_login(q.get("code", ""), q.get("state"), q.get("iss"))
            )
            outcome.append(error)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            message = (
                f"Jira sign-in failed: {html.escape(error)}"
                if error
                else "Jira is connected. You can close this tab."
            )
            self.wfile.write(f"<p style='font-family:system-ui'>{message}</p>".encode())

        def log_message(self, *args) -> None:
            pass

    port = urlparse(atlassian.REDIRECT_URI).port or 80
    try:
        server = HTTPServer(("127.0.0.1", port), Callback)
    except OSError:
        typer.echo(f"Port {port} is in use (is `autopilot serve` running?). Use Connect Jira in the web app.")
        raise typer.Exit(1) from None
    with server:
        url = atlassian.start_login()
        if not url:
            typer.echo(f"Jira is already connected ({atlassian.site()}).")
            return
        typer.echo(f"Opening Atlassian sign-in in your browser. If it doesn't open, visit:\n{url}")
        webbrowser.open(url)
        while not outcome:
            server.handle_request()
    if outcome[0]:
        typer.echo(f"Jira sign-in failed: {outcome[0]}")
        raise typer.Exit(1)
    typer.echo(f"Jira connected: {atlassian.site()}")


@app.command()
def login(
    service: Annotated[str, typer.Argument(help="github, jira or anthropic")],
) -> None:
    """Save a token or API key (typed in, never shown). Jira signs in with Atlassian in the browser."""
    if service == "github":
        config.save({"github_token": typer.prompt("GitHub token", hide_input=True)})
    elif service == "jira":
        _jira_login()
    elif service == "anthropic":
        config.save({"anthropic_api_key": typer.prompt("Anthropic API key", hide_input=True), "mode": "api"})
    else:
        raise typer.BadParameter("choose github, jira or anthropic")
    typer.echo(f"Saved {service}.")
