"""What Auto-Pilot does. Every job is a *run*: stored, logged, and shown in the app.

Jobs run one at a time in a background thread. `start()` returns the run id at once;
`wait()` follows a run until it ends (used by the CLI).
"""

import json
import re
import threading
import time
import traceback
from typing import Any

from autopilot import config, git_ops, llm, mcp_tools, store, trackers

_lock = threading.Lock()  # one job at a time: they share the repository clones


def start(kind: str, repo: str = "", target: str = "") -> int:
    run_id = store.new_run(kind, repo, target)
    threading.Thread(target=_execute, args=(run_id,), daemon=True).start()
    return run_id


def wait(run_id: int, on_log=None) -> dict[str, Any]:
    seen = 0
    while True:
        run = store.get_run(run_id) or {}
        if on_log and len(run.get("log", "")) > seen:
            on_log(run["log"][seen:])
            seen = len(run["log"])
        if run.get("status") in ("done", "failed"):
            return run
        time.sleep(1)


def _execute(run_id: int) -> None:
    with _lock:
        run = store.get_run(run_id)
        assert run
        store.update_run(run_id, status="running")

        def log(line: str) -> None:
            store.append_log(run_id, line)

        try:
            handler = {
                "issue": work_on_issue,
                "task": work_on_task,
                "question": answer_question,
                "review": review_pr,
                "autopilot": autopilot,
                "merge": merge_pr,
            }[run["kind"]]
            result = handler(run_id, run["repo"], run["target"], log)
            store.update_run(run_id, status="done", **result)
            log("Done.")
        except Exception as exc:  # a failed run must say why, whatever went wrong
            log(f"Failed: {exc}")
            if not isinstance(exc, (RuntimeError, ValueError, mcp_tools.ToolError)):
                log(traceback.format_exc(limit=3))
            store.update_run(run_id, status="failed", result=str(exc))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "change"


def _open_pr(run_id: int, repo: str, title: str, task: str, footer: str, log) -> str:
    """Clone, let Claude change the code, push a branch, open a pull request."""
    branch = f"autopilot/{run_id}-{_slug(title)}"
    log(f"Preparing {repo} on branch {branch}")
    path = git_ops.fresh_checkout(repo, branch)
    summary = llm.brain().code(path, task, log)
    if not git_ops.commit_and_push(path, branch, title):
        if summary:
            log(f"Claude said: {summary[:2000]}")
        raise RuntimeError("Claude made no changes, so there is nothing to propose")
    log("Pushed. Opening a pull request…")
    owner, name = repo.split("/", 1)
    pr = mcp_tools.github(
        "create_pull_request",
        owner=owner,
        repo=name,
        title=title,
        head=branch,
        base=git_ops.default_branch(path),
        body=f"{summary}\n\n{footer}\n\n_Opened by Auto-Pilot. Review before merging._",
    )
    url = pr.get("html_url") or pr.get("url", "") if isinstance(pr, dict) else str(pr)
    log(f"Pull request: {url}")
    return url


DECIDE_PROMPT = """A Jira ticket needs work in a GitHub repository. Decide where it goes.
If the work belongs in one of the repositories below, answer {{"repo": "owner/name"}}.
If it needs a new repository (the ticket asks to create one, or none below fits), answer
{{"new_repo": "short-kebab-case-name", "description": "one line"}}.
Answer with JSON only.

Repositories:
{repos}

Ticket {ref}: {title}
{body}"""


def _decide_repo(issue: trackers.Issue, log) -> str:
    """No repository chosen for a Jira ticket: Claude picks one of yours, or a new one is created."""
    log("No repository chosen: Claude is deciding where this goes…")
    known = trackers.my_repos()
    listing = "\n".join(f"- {r['name']}: {r['description'] or ''}".rstrip(": ") for r in known[:200])
    prompt = DECIDE_PROMPT.format(
        repos=listing or "(none)", ref=issue.ref, title=issue.title, body=issue.body[:4000]
    )
    choice = _json(llm.brain().ask(prompt))
    names = {r["name"] for r in known}
    if choice.get("repo") in names:
        log(f"Claude chose {choice['repo']}.")
        return choice["repo"]
    name = re.sub(r"[^\w.-]+", "-", str(choice.get("new_repo") or _slug(issue.title))).strip("-.")[:60]
    if not name:
        raise RuntimeError("Claude could not decide where this ticket goes; choose a repository")
    created = trackers.create_repo(name, private=True, description=str(choice.get("description", ""))[:200])
    store.add_repo(created)
    log(f"Created a new private repository: {created}")
    return created


def work_on_issue(run_id: int, repo: str, ref: str, log) -> dict[str, Any]:
    """`repo` chooses where a Jira ticket's work goes (empty: the linked repository, else Claude
    decides, which may create a new repository). GitHub issues always stay in their repo."""
    issue = trackers.get_issue(ref)
    if issue.source == "jira":
        issue.repo = repo or issue.repo or _decide_repo(issue, log)
    store.update_run(run_id, repo=issue.repo)
    log(f"{issue.ref}: {issue.title}")
    task = f"Resolve this issue.\n\nTitle: {issue.title}\n\n{issue.body or '(no description)'}"
    footer = f"Closes #{issue.ref.rsplit('#', 1)[1]}" if issue.source == "github" else f"Jira: {issue.ref}"
    url = _open_pr(run_id, issue.repo, f"{issue.ref.split('/')[-1]}: {issue.title}"[:120], task, footer, log)
    try:
        trackers.comment(issue, f"Auto-Pilot opened a pull request for this: {url}")
    except Exception as exc:  # the PR exists; a missing comment is not a failure
        log(f"Could not comment on the issue: {exc}")
    return {"pr_url": url}


def work_on_task(run_id: int, repo: str, text: str, log) -> dict[str, Any]:
    if not repo:
        raise ValueError("choose a repository for the task")
    title = text.strip().splitlines()[0][:100]
    url = _open_pr(run_id, repo, title, text, "Task given in Auto-Pilot.", log)
    return {"pr_url": url}


QUESTION_WORDS = {
    "what", "why", "how", "where", "which", "who", "when", "whats", "explain", "describe",
    "summarize", "summarise", "is", "are", "does", "do", "did", "should", "tell", "walk",
}  # fmt: skip
REQUEST_WORDS = {"can", "could", "would", "will", "please"}  # "Can you add X?" is a task


def is_question(text: str) -> bool:
    """Whether type-bar text asks about the code (answer it) rather than asks for a change (PR)."""
    words = re.findall(r"[a-z']+", text.lower())
    first = words[0].replace("'", "") if words else ""
    if first in REQUEST_WORDS:
        return False
    return text.strip().endswith("?") or first in QUESTION_WORDS


def answer_question(run_id: int, repo: str, question: str, log) -> dict[str, Any]:
    """Answer a question about a repository. Read-only: no branch, no pull request."""
    if not repo:
        raise ValueError("choose a repository for the question")
    log(f"Reading {repo}…")
    path = git_ops.fresh_checkout(repo)
    answer = llm.brain().explore(path, question, log)
    log("Answered.")
    return {"result": answer}


REVIEW_PROMPT = """Review this pull request diff. Look for real problems only: bugs, security issues,
missing error handling, broken tests. Ignore style preferences.
Answer with JSON only, no other text:
{{"summary": "one sentence", "issues": [{{"file": "path", "line": 0, "severity": "high|medium|low",
"problem": "what is wrong and how to fix it"}}]}}

Title: {title}

{diff}"""


def _json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise RuntimeError("Claude's answer was not in the expected format")
    return json.loads(match[0])


def review_pr(run_id: int, repo: str, number: str, log) -> dict[str, Any]:
    owner, name = repo.split("/", 1)
    pr = mcp_tools.github("pull_request_read", owner=owner, repo=name, pullNumber=int(number), method="get")
    diff = mcp_tools.github(
        "pull_request_read", owner=owner, repo=name, pullNumber=int(number), method="get_diff"
    )
    title = pr.get("title", "") if isinstance(pr, dict) else ""
    log(f"Reviewing #{number}: {title}")
    review = _json(llm.brain().ask(REVIEW_PROMPT.format(title=title, diff=str(diff)[:400_000])))
    issues = review.get("issues") or []
    log(f"{review.get('summary', '')} ({len(issues)} issue(s))")
    if issues:
        lines = [
            f"- **{i.get('severity', '?')}** `{i.get('file', '')}:{i.get('line', '')}`: "
            f"{i.get('problem', '')}"
            for i in issues
        ]
        body = "**Auto-Pilot review**\n\n" + review.get("summary", "") + "\n\n" + "\n".join(lines)
        mcp_tools.github("add_issue_comment", owner=owner, repo=name, issue_number=int(number), body=body)
        log("Posted the review as a comment.")
    return {"result": json.dumps(review)}


PICK_PROMPT = """You choose which issues an AI coding agent should attempt on its own.
Pick at most {limit} issues that are clear, small and self-contained (a code change can resolve them
without decisions from people). Skip vague, large, design or question issues.
Answer with JSON only: {{"picked": ["ref", ...], "why": "one sentence"}}

{issues}"""


def autopilot(run_id: int, repo: str, target: str, log) -> dict[str, Any]:
    """The scheduled job: pick doable issues in every repository and open PRs for them."""
    limit = int(config.load()["schedule_max_issues"])
    candidates = []
    for r in store.repos():
        try:
            candidates += trackers.list_issues(r["name"])
        except Exception as exc:
            log(f"Could not read issues of {r['name']}: {exc}")
    if not candidates:
        log("No open issues.")
        return {"result": "no issues"}
    listing = "\n\n".join(f"[{i.ref}] {i.title}\n{i.body[:800]}" for i in candidates[:60])
    choice = _json(llm.brain().ask(PICK_PROMPT.format(limit=limit, issues=listing)))
    known = {i.ref for i in candidates}
    picked = [ref for ref in choice.get("picked", []) if ref in known][:limit]
    log(f"Picked {picked or 'nothing'}: {choice.get('why', '')}")
    urls = []
    for ref in picked:
        child = store.new_run("issue", "", ref)
        log(f"Run {child}: {ref}")
        store.update_run(child, status="running")
        try:
            result = work_on_issue(child, "", ref, lambda line, c=child: store.append_log(c, line))
            store.update_run(child, status="done", **result)
            urls.append(result["pr_url"])
        except Exception as exc:
            store.append_log(child, f"Failed: {exc}")
            store.update_run(child, status="failed", result=str(exc))
    return {"result": json.dumps({"picked": picked, "pull_requests": urls})}


def merge_pr(run_id: int, repo: str, number: str, log) -> dict[str, Any]:
    """The user's approval: merge a pull request."""
    owner, name = repo.split("/", 1)
    mcp_tools.github(
        "merge_pull_request", owner=owner, repo=name, pullNumber=int(number), merge_method="squash"
    )
    log(f"Merged {repo}#{number}.")
    return {"result": "merged"}


def pull_requests(repo: str) -> list[dict[str, Any]]:
    """Open pull requests of a repository, for review or approval."""
    owner, name = repo.split("/", 1)
    data = mcp_tools.github("list_pull_requests", owner=owner, repo=name, state="open")
    items = trackers._items(data, "pull_requests")
    return [
        {
            "number": p.get("number"),
            "title": p.get("title", ""),
            "url": p.get("html_url") or p.get("url", ""),
            "branch": (p.get("head") or {}).get("ref", "") if isinstance(p.get("head"), dict) else "",
            "draft": bool(p.get("draft")),
            "by_autopilot": str((p.get("head") or {}).get("ref", "")).startswith("autopilot/")
            if isinstance(p.get("head"), dict)
            else False,
        }
        for p in items
    ]
