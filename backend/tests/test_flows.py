"""Whole flows: issue to PR, free task to PR, PR review, scheduled pick, approval (merge)."""

import json

from conftest import git

from autopilot import jobs, store, trackers


def run(kind: str, repo: str = "", target: str = "") -> dict:
    return jobs.wait(jobs.start(kind, repo, target))


def test_lists_issues_through_mcp_and_skips_pull_requests(github):
    store.add_repo("octo/shop")
    issues = trackers.list_issues("octo/shop")
    assert [i.ref for i in issues] == ["octo/shop#1", "octo/shop#2"]
    assert issues[0].title == "Greet by name"


def test_issue_to_pull_request(github, remote, brain):
    store.add_repo("octo/shop")
    done = run("issue", "", "octo/shop#1")
    assert done["status"] == "done", done["log"]
    assert done["pr_url"] == "https://github.example/octo/shop/pull/7"
    assert "greet() should take a name." in brain.tasks[0]

    calls = {c["tool"]: c for c in github()}
    pr = calls["create_pull_request"]
    assert pr["head"].startswith("autopilot/1-") and pr["base"] == "main"
    assert "Closes #1" in pr["body"] and "greet() now takes a name." in pr["body"]
    assert "pull/7" in calls["add_issue_comment"]["body"]
    # The branch really reached the remote, with the change, and main is untouched.
    assert "name" in git(remote, "show", f"{pr['head']}:app.py")
    assert "name" not in git(remote, "show", "main:app.py")


def test_free_task_to_pull_request(github, remote, brain):
    done = run("task", "octo/shop", "Make greet take a name\nKeep it short.")
    assert done["status"] == "done", done["log"]
    assert brain.tasks == ["Make greet take a name\nKeep it short."]
    assert any(
        c["tool"] == "create_pull_request" and c["title"] == "Make greet take a name" for c in github()
    )


def test_jira_ticket_goes_to_the_repository_you_choose(github, remote, brain, monkeypatch):
    jira_calls = []

    def jira(tool, **args):
        jira_calls.append((tool, args))
        return {"key": "NEW-3", "summary": "Greeting service", "description": "Say hi by name."}

    monkeypatch.setattr("autopilot.mcp_tools.jira", jira)
    done = run("issue", "octo/shop", "NEW-3")
    assert done["status"] == "done", done["log"]
    assert done["repo"] == "octo/shop" and done["pr_url"].endswith("/pull/7")
    pr = next(c for c in github() if c["tool"] == "create_pull_request")
    assert "Jira: NEW-3" in pr["body"] and pr["title"].startswith("NEW-3: Greeting service")
    assert jira_calls[-1][0] == "addOrEditJiraIssueComment" and "pull/7" in jira_calls[-1][1]["commentBody"]


def test_jira_ticket_without_a_repository_lets_claude_decide(github, remote, brain, monkeypatch):
    ticket = {"key": "NEW-4", "summary": "Start a greeting service", "description": "A new repo."}
    monkeypatch.setattr("autopilot.mcp_tools.jira", lambda tool, **args: ticket)
    monkeypatch.setattr(
        "autopilot.trackers.my_repos", lambda refresh=False: [{"name": "octo/shop", "description": ""}]
    )

    brain.answers = ['{"repo": "octo/shop"}']  # an existing repository fits
    done = run("issue", "", "NEW-4")
    assert done["status"] == "done" and done["repo"] == "octo/shop", done["log"]
    assert "Claude chose octo/shop" in done["log"]

    created = []
    monkeypatch.setattr(
        "autopilot.trackers.create_repo",
        lambda name, private=True, description="": created.append(name) or "octo/shop",
    )
    brain.answers = ['{"new_repo": "greeting service!", "description": "Greets"}']  # needs a new one
    done = run("issue", "", "NEW-4")
    assert created == ["greeting-service"] and "Created a new private repository" in done["log"]
    assert any(r["name"] == "octo/shop" for r in store.repos())


def test_question_is_answered_without_a_branch_or_pull_request(github, remote, brain):
    done = run("question", "octo/shop", "What is in this repo?")
    assert done["status"] == "done", done["log"]
    assert done["result"] == "It has app.py." and not done["pr_url"]
    assert not any(c["tool"] == "create_pull_request" for c in github())
    assert git(remote, "branch", "--list", "autopilot/*") == ""


def test_type_bar_tells_questions_from_tasks():
    for text in ["tell me about this repo", "What does greet do", "how is auth done?", "Explain the CLI"]:
        assert jobs.is_question(text), text
    for text in ["Add a dark mode", "Can you fix the login bug?", "Show prices with two decimals"]:
        assert not jobs.is_question(text), text


def test_no_change_means_no_pull_request(github, remote, monkeypatch):
    class Idle:
        def code(self, workdir, task, log):
            return "nothing to do"

    monkeypatch.setattr("autopilot.llm.brain", lambda: Idle())
    done = run("task", "octo/shop", "do nothing")
    assert done["status"] == "failed" and "no changes" in done["log"]
    assert "Claude said: nothing to do" in done["log"]
    assert not any(c["tool"] == "create_pull_request" for c in github())


def test_review_comments_only_when_there_are_problems(github, brain):
    found = {
        "summary": "Typo breaks greet.",
        "issues": [{"file": "app.py", "line": 1, "severity": "high", "problem": "`nam` is undefined"}],
    }
    brain.answers = [json.dumps(found), json.dumps({"summary": "Fine.", "issues": []})]
    assert run("review", "octo/shop", "7")["status"] == "done"
    assert run("review", "octo/shop", "7")["status"] == "done"
    comments = [c for c in github() if c["tool"] == "add_issue_comment"]
    assert len(comments) == 1 and "`nam` is undefined" in comments[0]["body"]


def test_scheduled_run_picks_doable_issues_only(github, remote, brain):
    store.add_repo("octo/shop")
    brain.answers = ['{"picked": ["octo/shop#1", "made/up#9"], "why": "small and clear"}']
    done = run("autopilot")
    assert done["status"] == "done", done["log"]
    assert json.loads(done["result"])["picked"] == ["octo/shop#1"]
    assert [c["title"] for c in github() if c["tool"] == "create_pull_request"] == ["shop#1: Greet by name"]


def test_approval_merges(github):
    assert run("merge", "octo/shop", "7")["status"] == "done"
    assert any(c["tool"] == "merge_pull_request" and c["pullNumber"] == 7 for c in github())


def test_bad_refs_fail_with_a_reason(github):
    done = run("issue", "", "not an issue")
    assert done["status"] == "failed" and "not an issue" in done["log"]
    done = run("issue", "", "SHOP-1")
    assert done["status"] == "failed" and "Jira is not connected" in done["log"]


def test_jira_project_without_jira_connected_still_lists_github_issues(github):
    store.add_repo("octo/shop", "SHOP")
    assert [i.ref for i in trackers.list_issues("octo/shop")] == ["octo/shop#1", "octo/shop#2"]


def test_open_pull_requests_marks_autopilot_ones(github):
    [pr] = jobs.pull_requests("octo/shop")  # the server wraps this list as {"result": [...]}
    assert pr["number"] == 7 and pr["by_autopilot"] is True
