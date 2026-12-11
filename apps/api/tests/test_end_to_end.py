"""A Jira issue to a draft pull request, through the real CLI, API, database and runner."""

import json
import threading
import time
from pathlib import Path

import httpx
from autopilot_contracts.agents import AgentMode
from autopilot_engine.process import CancelToken
from stand_ins import NEW_CODE, ScriptedAgent, git


def branches(remote: Path) -> list[str]:
    return git(remote, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()


def test_issue_to_draft_pull_request(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    listed = json.loads(stack.ap("tasks", "list", "--json").stdout)
    assert {t["key"] for t in listed} == {"SHOP-1", "SHOP-2"}

    stack.ap("run", "SHOP-1", "--detach")
    runner = stack.runner()
    assert runner.run_once()

    waiting = stack.run("RUN-1")
    assert waiting["status"] == "awaiting_approval"
    assert "## Plan 1" in waiting["approval"]["content"]
    assert runner.claim() is None  # a waiting run holds no runner
    assert not stack.services.pulls
    stack.ap("run", "SHOP-1", "--detach", code=5)  # one active run per issue

    stack.ap("runs", "approve", "RUN-1", "--yes")
    assert runner.run_once()

    done = stack.run("RUN-1")
    assert done["status"] == "pr_created", done
    assert done["pr_url"].endswith("/pull/1")
    [pull] = stack.services.pulls
    assert pull["draft"] is True
    assert pull["head"] == "autopilot/shop-1-1" and pull["base"] == "main"
    assert set(branches(stack.remote)) == {"main", "autopilot/shop-1-1"}
    assert git(stack.remote, "show", "autopilot/shop-1-1:app.py") == NEW_CODE
    assert "name" not in git(stack.remote, "show", "main:app.py")
    assert "+def greet(name):" in done["artifacts"]["change.patch"]

    stack.background("outbox")
    stack.background("outbox")
    assert len(stack.services.comments["SHOP-1"]) == 1
    assert stack.services.issues["SHOP-1"]["status"] == "In Review"
    assert all(update["sent"] for update in stack.run("RUN-1")["jira_updates"])

    logs = stack.ap("runs", "logs", "RUN-1").output
    assert "implement" in logs and "publish" in logs
    stack.ap("run", "SHOP-1", "--detach", code=5)  # its pull request is still open

    stack.services.pulls[0].update(state="closed", merged=True)
    stack.background("poll")
    assert json.loads(stack.ap("tasks", "show", "SHOP-1", "--json").stdout)["state"] == "done"
    assert "merged" in stack.ap("pr", "list").output


def test_following_a_run_without_approval_ends_at_the_pull_request(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    runner = stack.runner()
    worker = threading.Thread(
        target=lambda: [time.sleep(0.2) or runner.run_once() for _ in range(25)], daemon=True
    )
    worker.start()
    output = stack.ap("run", "SHOP-2", "--no-plan-approval", "--no-input").output
    worker.join(timeout=30)
    assert "Pull request:" in output and "validate" in output


def test_plan_can_be_revised_then_rejected_and_retried(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    stack.ap("run", "SHOP-1", "--detach")
    runner = stack.runner()
    runner.run_once()
    stale = stack.run("RUN-1")["approval"]["hash"]

    stack.ap("runs", "revise", "RUN-1", "--comment", "use a default", "--yes")
    runner.run_once()
    assert "## Plan 2" in stack.run("RUN-1")["approval"]["content"]
    response = httpx.post(
        f"{stack.url}/api/v1/runs/RUN-1/approve",
        json={"content_hash": stale},
        headers={"Authorization": f"Bearer {stack.api()._http.headers['authorization'][7:]}"},
    )
    assert response.status_code == 409

    stack.ap("runs", "reject", "RUN-1", "--yes")
    assert stack.run("RUN-1")["status"] == "rejected"
    stack.ap("runs", "retry", "RUN-1")
    assert stack.run("RUN-2")["retry_of"] == "RUN-1"
    assert branches(stack.remote) == ["main"]


def test_failing_validation_never_produces_a_pull_request(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    broken = ScriptedAgent(lambda ws, _: (ws / "app.py").write_text("broken\n") and None)
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    stack.runner(broken).run_once()
    result = stack.run("RUN-1")
    assert result["status"] == "failed" and "repair limit" in result["detail"]
    assert not stack.services.pulls and branches(stack.remote) == ["main"]
    stack.background("outbox")
    assert not stack.services.comments


def test_cancel_stops_a_working_agent(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    editing = threading.Event()

    def wait_for_cancel(workspace: Path, cancel: CancelToken) -> None:
        editing.set()
        deadline = time.monotonic() + 30
        while not cancel.cancelled and time.monotonic() < deadline:
            time.sleep(0.02)
        assert cancel.cancelled

    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    runner = stack.runner(ScriptedAgent(wait_for_cancel))
    worker = threading.Thread(target=runner.run_once, daemon=True)
    worker.start()
    assert editing.wait(30)
    stack.ap("runs", "cancel", "RUN-1")
    worker.join(timeout=30)
    assert stack.run("RUN-1")["status"] == "cancelled"
    assert not stack.services.pulls


def test_a_silent_runner_loses_the_job_and_the_run_resumes(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    runner = stack.runner()
    first = runner.claim()  # and then nothing, as if the process had died
    assert first and first.epoch == 1

    stack.sql("update job set lease_expires_at = now() - interval '1 second'")
    stack.background("reap")
    assert stack.run("RUN-1")["status"] == "queued"
    assert stack.runner(name="other").claim() is None  # the workspace belongs to the first

    second = runner.claim()
    assert second and second.epoch == 2
    old = runner.client._http.post(f"/runner/jobs/{first.job_id}/heartbeat", json={"epoch": 1})
    assert old.status_code == 409
    runner.handle(second)
    assert stack.run("RUN-1")["status"] == "pr_created"
    assert len(stack.services.pulls) == 1


def test_usage_limit_parks_and_pause_holds_work(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    limited = {"on": True}

    def edit(workspace: Path, _: CancelToken) -> None:
        (workspace / "app.py").write_text(NEW_CODE)

    agent = ScriptedAgent(edit)
    original = agent.run

    def run(request, on_event, cancel):  # type: ignore[no-untyped-def]
        from autopilot_contracts.agents import AgentResult, ErrorCategory

        if limited["on"] and request.mode is AgentMode.IMPLEMENT:
            return AgentResult(duration_seconds=0, error_category=ErrorCategory.USAGE_LIMITED)
        return original(request, on_event, cancel)

    agent.run = run  # type: ignore[method-assign]
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    runner = stack.runner(agent)
    runner.run_once()
    assert stack.run("RUN-1")["status"] == "parked"

    limited["on"] = False
    stack.sql("update run set parked_until = now() - interval '1 second'")
    stack.background("reap")
    stack.ap("pause")
    assert runner.claim() is None
    stack.ap("resume")
    runner.run_once()
    assert stack.run("RUN-1")["status"] == "pr_created"
    assert agent.calls.count(AgentMode.PLAN) == 1


def test_a_protected_file_is_shown_and_needs_approval(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    add_dependency = ScriptedAgent(
        lambda ws, _: (ws / "package.json").write_text('{"name": "x"}\n') and None
    )
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    runner = stack.runner(add_dependency)
    runner.run_once()
    waiting = stack.run("RUN-1")
    assert waiting["approval"]["kind"] == "diff"
    assert "package.json" in waiting["approval"]["content"]
    assert "package.json" in waiting["artifacts"]["change.patch"]
    assert not stack.services.pulls

    stack.ap("runs", "approve", "RUN-1", "--yes")
    runner.run_once()
    assert stack.run("RUN-1")["status"] == "pr_created"


def test_two_runners_claiming_at_once_get_one_job(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    runners = [stack.runner(name=f"runner-{n}") for n in range(4)]
    stack.ap("run", "SHOP-1", "--detach")
    start = threading.Barrier(len(runners))
    claimed = []

    def claim(runner) -> None:  # type: ignore[no-untyped-def]
        start.wait()
        claimed.append(runner.claim())

    threads = [threading.Thread(target=claim, args=(runner,)) for runner in runners]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert len(claimed) == 4 and len([job for job in claimed if job]) == 1


def test_the_log_stream_continues_after_a_reconnect(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    stack.runner().run_once()
    headers = {"Authorization": stack.api()._http.headers["authorization"]}
    url = f"{stack.url}/api/v1/runs/RUN-1/stream"

    def ids(extra: dict[str, str]) -> list[int]:
        text = httpx.get(url, headers=headers | extra, timeout=30).text
        assert text.rstrip().endswith("data: {}")  # the stream ended by itself
        return [int(line[4:]) for line in text.splitlines() if line.startswith("id: ")]

    everything = ids({})
    assert everything == list(range(1, len(everything) + 1))
    assert ids({"Last-Event-ID": "5"}) == everything[5:]


def test_jira_updates_are_not_repeated_after_a_lost_acknowledgement(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    stack.ap("run", "SHOP-1", "--detach", "--no-plan-approval")
    stack.runner().run_once()
    stack.background("outbox")
    # As if the API died after Jira accepted the messages but before recording that.
    stack.sql("update outbox set sent_at = null")
    stack.background("outbox")
    assert len(stack.services.comments["SHOP-1"]) == 1
    assert all(update["sent"] for update in stack.run("RUN-1")["jira_updates"])


def test_repositories_can_be_changed_and_removed(stack) -> None:  # type: ignore[no-untyped-def]
    stack.connect()
    stack.ap("repo", "configure", "octo/shop", "--review-status", "Code Review")
    listed = json.loads(stack.ap("repo", "list", "--json").stdout)
    assert listed[0]["review_status"] == "Code Review"
    stack.ap("repo", "remove", "octo/shop")
    assert json.loads(stack.ap("repo", "list", "--json").stdout) == []
    stack.ap("run", "SHOP-1", "--detach", code=5)  # nothing is mapped to SHOP now
