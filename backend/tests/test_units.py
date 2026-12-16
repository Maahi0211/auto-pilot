"""Settings, the API agent's file tools, result parsing and the HTTP API."""

import pytest
from fastapi.testclient import TestClient

from autopilot import config, store, trackers
from autopilot.llm import FileTools
from autopilot.server import app


def test_secrets_are_never_shown(monkeypatch):
    config.save({"github_token": "ghp_secret", "mode": "api"})
    shown = config.public()
    assert shown["github_token"] == "********" and shown["mode"] == "api"
    config.save({"github_token": "********"})  # the masked value means "unchanged"
    assert config.load()["github_token"] == "ghp_secret"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-env")
    assert (
        config.load()["anthropic_api_key"] == "sk-env" and config.public()["anthropic_api_key"] == "********"
    )
    # Settings from older versions (the Jira API token) are ignored, then dropped on the next save.
    (config.HOME / "settings.json").write_text('{"jira_token": "old-secret", "mode": "api"}')
    assert "jira_token" not in config.load() and "jira_token" not in config.public()
    config.save({"mode": "claude_code"})
    assert "old-secret" not in (config.HOME / "settings.json").read_text()
    with pytest.raises(ValueError):
        config.save({"nope": 1})


def test_file_tools_stay_inside_the_repository(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("secret")
    (tmp_path / "a.py").write_text("x = 1\n")
    tools = FileTools(tmp_path)
    assert tools.run("list_files", {"path": "."}) == "a.py"
    assert tools.run("search", {"text": "x ="}) == "a.py:1: x = 1"
    tools.run("write_file", {"path": "pkg/b.py", "content": "y"})
    assert (tmp_path / "pkg" / "b.py").read_text() == "y"
    for bad in ("../outside.txt", ".git/config", str(tmp_path.parent / "z")):
        with pytest.raises(ValueError):
            tools.run("read_file", {"path": bad})
    reader = FileTools(tmp_path, read_only=True)
    assert reader.run("read_file", {"path": "a.py"}) == "x = 1\n"
    with pytest.raises(ValueError):
        reader.run("write_file", {"path": "a.py", "content": "gone"})
    assert (tmp_path / "a.py").read_text() == "x = 1\n"


def test_atlassian_sign_in_is_stored_and_refreshed_when_expired():
    import asyncio

    from mcp.shared.auth import OAuthToken

    from autopilot import atlassian, mcp_tools

    with pytest.raises(mcp_tools.ToolError, match="not connected"):
        atlassian.call("getJiraIssue", issueIdOrKey="AA-1")
    storage = atlassian._Storage()
    asyncio.run(storage.set_tokens(OAuthToken(access_token="a", refresh_token="r", expires_in=3600)))
    assert atlassian.connected()
    fresh = asyncio.run(storage.get_tokens())
    assert fresh.refresh_token == "r" and 3000 < fresh.expires_in <= 3540
    saved = atlassian._read()
    saved["tokens"]["expires_at"] = 1  # long expired: the SDK must see it as expired, so it refreshes
    atlassian._write(saved)
    assert asyncio.run(storage.get_tokens()).expires_in == -1
    atlassian._write(saved | {"site_url": "https://acme.atlassian.net"})
    assert atlassian.browse_url("AA-2") == "https://acme.atlassian.net/browse/AA-2"
    atlassian.disconnect()
    assert not atlassian.connected()


def test_jira_results_in_either_shape():
    flat = {"issues": [{"key": "SHOP-1", "summary": "Fix", "description": "d"}]}
    nested = {
        "data": {"issues": [{"key": "SHOP-2", "fields": {"summary": "Fix 2", "status": {"name": "To Do"}}}]}
    }
    assert trackers._jira_issue("o/r", trackers._items(flat, "issues")[0]).title == "Fix"
    assert trackers._jira_issue("o/r", trackers._items(nested, "issues")[0]).title == "Fix 2"


def test_jira_tickets_are_not_tied_to_a_repository(monkeypatch):
    monkeypatch.setattr("autopilot.atlassian.connected", lambda: True)
    store.add_repo("octo/shop", "SHOP")
    found = {"issues": [{"key": "SHOP-1", "summary": "Fix"}, {"key": "NEW-3", "summary": "Start a repo"}]}
    monkeypatch.setattr("autopilot.mcp_tools.jira", lambda tool, **args: found)
    assert [(i.ref, i.repo) for i in trackers.jira_issues()] == [("SHOP-1", "octo/shop"), ("NEW-3", "")]


def test_create_repository_names(monkeypatch):
    calls = []

    def github(tool, **args):
        calls.append((tool, args))
        if tool == "get_me":
            return {"login": "jordan"}
        owner = args.get("organization", "jordan")
        return (
            {"id": 1, "url": f"https://github.com/{owner}/{args['name']}"} if args["name"] != "bare" else "ok"
        )

    monkeypatch.setattr("autopilot.mcp_tools.github", github)
    assert trackers.create_repo("tool") == "jordan/tool"
    assert calls[0][1] == {"name": "tool", "description": "", "private": True, "autoInit": True}
    assert trackers.create_repo("acme/tool", private=False) == "acme/tool"
    assert calls[-1][1]["organization"] == "acme" and calls[-1][1]["private"] is False
    assert trackers.create_repo("bare") == "jordan/bare"  # no url in the answer: ask who we are


def test_http_api(monkeypatch):
    started = []
    monkeypatch.setattr(
        "autopilot.jobs.start", lambda kind, repo="", target="": started.append((kind, repo, target)) or 1
    )
    with TestClient(app) as client:
        assert client.post("/api/repos", json={"name": "octo/shop", "jira_project": "shop"}).is_success
        assert client.get("/api/repos").json() == [{"name": "octo/shop", "jira_project": "SHOP"}]
        assert client.post("/api/repos", json={"name": "not a repo"}).status_code == 422

        client.post("/api/tasks", json={"repo": "octo/shop", "text": "octo/shop#4"})
        client.post("/api/tasks", json={"repo": "octo/shop", "text": "shop-9"})
        client.post("/api/tasks", json={"repo": "octo/shop", "text": "Add a README"})
        client.post("/api/tasks", json={"repo": "octo/shop", "text": "how does it work?"})
        assert [s[0] for s in started] == ["issue", "issue", "task", "question"]

        finished, going = store.new_run("task", "octo/shop", "a"), store.new_run("task", "octo/shop", "b")
        store.update_run(finished, status="done")
        store.update_run(going, status="running")
        assert client.delete("/api/runs").json() == {"cleared": 1}
        assert [r["id"] for r in client.get("/api/runs").json()] == [going]

        saved = client.put("/api/settings", json={"github_token": "t0k", "schedule_enabled": True})
        assert saved.json()["github_token"] == "********" and saved.json()["next_run"]
        assert client.put("/api/settings", json={"schedule_cron": "nonsense"}).status_code == 400
        assert client.put("/api/settings", json={"mode": "other"}).status_code == 400


def test_mcp_server_for_claude_code(tmp_path):
    """`autopilot mcp` speaks MCP over stdio, as `claude mcp add` will run it."""
    import asyncio
    import os
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from autopilot import store

    store.add_repo("octo/shop")  # in this test's data folder, passed on below

    async def talk():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-c", "from autopilot.cli import app; app()", "mcp"],
            env={**os.environ, "AUTOPILOT_HOME": str(config.HOME)},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                repos = await session.call_tool("list_repos", {})
                return tools, repos

    tools, repos = asyncio.run(talk())
    assert {"list_issues", "work_on_issue", "give_task", "review_pull_request", "get_run"} <= tools
    assert "octo/shop" in "".join(getattr(c, "text", "") for c in repos.content)


def test_tool_results_in_every_shape():
    from types import SimpleNamespace as NS

    from autopilot.mcp_tools import ToolError, _decode

    def result(*texts, structured=None, error=False):
        return NS(content=[NS(text=t) for t in texts], structured_content=structured, is_error=error)

    assert _decode(result('{"a": 1}')) == {"a": 1}
    assert _decode(result('{"a": 1}', '{"a": 2}')) == [{"a": 1}, {"a": 2}]  # one block per item
    assert _decode(result("plain words")) == "plain words"
    assert _decode(result("ignored", structured={"result": [1]})) == {"result": [1]}
    with pytest.raises(ToolError, match="bad credentials"):
        _decode(result("bad credentials", error=True))


def test_my_repos_pages_skips_archived_and_caches(monkeypatch):
    from types import SimpleNamespace as NS

    from autopilot import mcp_tools

    calls = []

    def fake_get(url, params, headers, timeout):
        calls.append(params["page"])
        assert headers["Authorization"] == "Bearer t0k" and url.endswith("/user/repos")
        count = 100 if params["page"] == 1 else 3
        batch = [
            {"full_name": f"o/r{params['page']}-{i}", "private": i == 0, "archived": i == 1}
            for i in range(count)
        ]
        return NS(status_code=200, is_error=False, json=lambda: batch)

    monkeypatch.setattr(trackers.httpx, "get", fake_get)
    monkeypatch.setattr(trackers, "_cache", {})
    with pytest.raises(mcp_tools.ToolError, match="not connected"):
        trackers.my_repos()
    config.save({"github_token": "t0k"})
    repos = trackers.my_repos()
    assert calls == [1, 2] and len(repos) == 101  # two archived ones left out
    assert repos[0] == {"name": "o/r1-0", "private": True, "description": "", "pushed_at": ""}
    trackers.my_repos()
    assert calls == [1, 2]  # cached
    trackers.my_repos(refresh=True)
    assert calls == [1, 2, 1, 2]
