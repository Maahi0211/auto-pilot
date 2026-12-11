"""Signing in, connecting Jira and GitHub, repositories and tasks."""

import webbrowser
from pathlib import Path
from typing import Annotated, Any

import typer
from autopilot_client import ApiClient, ApiError, load_json, save_secret_json

from autopilot_cli.common import (
    EXIT_NOT_FOUND,
    EXIT_USAGE,
    Json,
    api_url,
    clean,
    client,
    console,
    emit,
    fail,
    handled,
    table,
)

connect_app = typer.Typer(no_args_is_help=True, help="Connect Jira and GitHub.")
repo_app = typer.Typer(no_args_is_help=True, help="Repositories Auto-Pilot may work on.")
tasks_app = typer.Typer(no_args_is_help=True, help="Jira issues.")
pr_app = typer.Typer(no_args_is_help=True, help="Pull requests Auto-Pilot opened.")
config_app = typer.Typer(no_args_is_help=True, help="CLI settings.")


@handled
def login(
    url: Annotated[str | None, typer.Option(help="API address.")] = None,
    password: Annotated[
        str | None, typer.Option(envvar="AUTOPILOT_PASSWORD", help="Prefer the prompt.")
    ] = None,
) -> None:
    """Sign in. The first time, this creates your password."""
    base = (url or api_url()).rstrip("/")
    api = ApiClient(base)
    first = api.get("/auth/status")["setup_required"]
    if password is None:
        if first:
            console.print("First sign-in: choose a password of at least 8 characters.")
        password = typer.prompt("Password", hide_input=True, confirmation_prompt=first)
    path = "/auth/setup" if first else "/auth/login"
    token = api.post(path, {"password": password, "kind": "cli"})["token"]
    save_secret_json("cli.json", {"api_url": base, "token": token})
    console.print(f"Signed in to {base}")


@handled
def logout() -> None:
    """Sign out and delete the stored token."""
    if load_json("cli.json").get("token"):
        client().post("/auth/logout")
    save_secret_json("cli.json", {"api_url": api_url()})
    console.print("Signed out")


@config_app.command("show")
def config_show(as_json: Json = False) -> None:
    """Where the CLI points. Tokens are never printed."""
    data = load_json("cli.json")
    shown = {"api_url": api_url(), "signed_in": bool(data.get("token"))}
    if as_json:
        emit(shown)
    else:
        for key, value in shown.items():
            console.print(f"{key}: {value}")


@connect_app.command("jira")
@handled
def connect_jira(
    site: Annotated[str, typer.Option(prompt="Jira site (https://you.atlassian.net)")],
    email: Annotated[str, typer.Option(prompt="Jira account email")],
) -> None:
    """Connect Jira. The API token is asked for without echo."""
    console.print(
        "Create a token at https://id.atlassian.com/manage-profile/security/api-tokens\n"
        'Use "Create API token", not the "with scopes" kind.'
    )
    token = typer.prompt("Jira API token", hide_input=True)
    result = client().put(
        "/integrations/jira", {"site_url": site, "email": email, "api_token": token}
    )
    console.print(f"Connected to {result['site_url']} as {clean(result['account'])}")


@connect_app.command("github")
@handled
def connect_github() -> None:
    """Connect GitHub with a fine-grained token, asked for without echo."""
    console.print(
        "Create a fine-grained token at https://github.com/settings/personal-access-tokens\n"
        "Limit it to the repositories you want, with Contents and Pull requests: read and write."
    )
    token = typer.prompt("GitHub token", hide_input=True)
    result = client().put("/integrations/github", {"token": token})
    console.print(f"Connected to GitHub as {clean(result['account'])}")


@connect_app.command("status")
@handled
def connect_status(as_json: Json = False) -> None:
    data = client().get("/integrations")
    if as_json:
        emit(data)
        return
    for name, value in data.items():
        console.print(f"{name}: {clean(value['account']) if value else 'not connected'}")


@connect_app.command("remove")
@handled
def connect_remove(kind: Annotated[str, typer.Argument(help="jira or github")]) -> None:
    """Delete a stored token."""
    if kind not in ("jira", "github"):
        raise fail("choose jira or github", EXIT_USAGE)
    client().delete(f"/integrations/{kind}")
    console.print(f"Removed {kind}")


def _find_repo(api: ApiClient, name: str) -> dict[str, Any]:
    for repo in api.get("/repositories"):
        if repo["full_name"].lower() == name.lower():
            return dict(repo)
    raise fail(f"{name} is not connected", EXIT_NOT_FOUND)


ConfigFile = Annotated[
    Path | None,
    typer.Option(
        exists=True, dir_okay=False, help="autopilot.yaml to use if the repository has none."
    ),
]


@repo_app.command("add")
@handled
def repo_add(
    full_name: Annotated[str, typer.Argument(help="owner/name")],
    jira_project: Annotated[str, typer.Option("--jira-project", help="Jira project key.")],
    branch: Annotated[str | None, typer.Option(help="Base branch.")] = None,
    review_status: Annotated[str, typer.Option(help="Jira status after the PR.")] = "In Review",
    config_file: ConfigFile = None,
) -> None:
    """Connect a repository to a Jira project."""
    body = {
        "full_name": full_name,
        "jira_project_key": jira_project.upper(),
        "default_branch": branch,
        "review_status": review_status,
        "config_yaml": config_file.read_text() if config_file else None,
    }
    repo = client().post("/repositories", body)
    console.print(f"Added {repo['full_name']} ({repo['default_branch']})")
    if not repo["has_config_file"] and not config_file:
        console.print(
            "[yellow]It has no autopilot.yaml. Commit one (see autopilot.example.yaml) or "
            "pass --config-file with `ap repo configure`.[/]"
        )


@repo_app.command("list")
@handled
def repo_list(as_json: Json = False) -> None:
    repos = client().get("/repositories")
    if as_json:
        emit(repos)
        return
    table(
        ["Repository", "Branch", "Jira project", "Review status"],
        [
            [r["full_name"], r["default_branch"], r["jira_project_key"], r["review_status"]]
            for r in repos
        ],
        "No repositories. Add one: ap repo add owner/name --jira-project KEY",
    )


@repo_app.command("configure")
@handled
def repo_configure(
    full_name: str,
    jira_project: Annotated[str | None, typer.Option("--jira-project")] = None,
    branch: str | None = None,
    review_status: str | None = None,
    config_file: ConfigFile = None,
) -> None:
    """Change a repository's settings."""
    changes = {
        "jira_project_key": jira_project.upper() if jira_project else None,
        "default_branch": branch,
        "review_status": review_status,
        "config_yaml": config_file.read_text() if config_file else None,
    }
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes:
        raise fail("nothing to change", EXIT_USAGE)
    api = client()
    api.patch(f"/repositories/{_find_repo(api, full_name)['id']}", changes)
    console.print("Updated")


@repo_app.command("remove")
@handled
def repo_remove(full_name: str) -> None:
    api = client()
    api.delete(f"/repositories/{_find_repo(api, full_name)['id']}")
    console.print(f"Removed {full_name}")


@tasks_app.command("list")
@handled
def tasks_list(
    sync: Annotated[bool, typer.Option(help="Read Jira first.")] = True,
    as_json: Json = False,
) -> None:
    """Open issues in the mapped Jira projects."""
    api = client()
    if sync:
        api.post("/tasks/sync")
    tasks = api.get("/tasks")
    if as_json:
        emit(tasks)
        return
    table(
        ["Key", "State", "Jira status", "Priority", "Title"],
        [[t["key"], t["state"], t["jira_status"], t["priority"], t["title"]] for t in tasks],
        "No tasks. Connect Jira and add a repository first.",
    )


@tasks_app.command("show")
@handled
def tasks_show(key: str, as_json: Json = False) -> None:
    api = client()
    try:
        task = api.get(f"/tasks/{key}")
    except ApiError as exc:
        if exc.status != 404:
            raise
        api.post("/tasks/sync")
        task = api.get(f"/tasks/{key}")
    if as_json:
        emit(task)
        return
    console.print(f"{task['key']}  {clean(task['title'])}", highlight=False)
    console.print(f"{task['state']} | {clean(task['jira_status'])} | {clean(task['url'])}")
    console.print(clean(task["description"]) or "(no description)", highlight=False)


@pr_app.command("list")
@handled
def pr_list(as_json: Json = False) -> None:
    runs = client().get("/pull-requests")
    if as_json:
        emit(runs)
        return
    table(
        ["Run", "Task", "State", "URL"],
        [[r["id"], r["task_key"], r["pr_state"], r["pr_url"]] for r in runs],
        "No pull requests yet.",
    )


@pr_app.command("open")
@handled
def pr_open(run_id: str) -> None:
    """Open a run's pull request in your browser."""
    url = client().get(f"/runs/{run_id}")["pr_url"]
    if not url or not url.startswith("https://"):
        raise fail("that run has no pull request", EXIT_NOT_FOUND)
    console.print(clean(url))
    webbrowser.open(url)
