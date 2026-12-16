"""SQLite storage: repositories and runs. Nothing else is stored."""

import sqlite3
import time
from contextlib import contextmanager
from typing import Any

from autopilot import config

SCHEMA = """
create table if not exists repo (
    name text primary key,          -- owner/name on GitHub
    jira_project text default ''    -- optional Jira project key, e.g. SHOP
);
create table if not exists run (
    id integer primary key autoincrement,
    kind text not null,             -- issue, task, review, autopilot
    repo text default '',
    target text default '',         -- issue ref, PR number or the task text
    status text default 'queued',   -- queued, running, done, failed
    log text default '',
    pr_url text default '',
    result text default '',
    created_at real,
    updated_at real
);
"""


@contextmanager
def db():
    config.HOME.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.HOME / "autopilot.db", timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# repositories


def repos() -> list[dict[str, Any]]:
    with db() as conn:
        return [dict(r) for r in conn.execute("select * from repo order by name")]


def add_repo(name: str, jira_project: str = "") -> dict[str, Any]:
    with db() as conn:
        conn.execute(
            "insert into repo(name, jira_project) values(?, ?) "
            "on conflict(name) do update set jira_project = excluded.jira_project",
            (name, jira_project.upper()),
        )
    return {"name": name, "jira_project": jira_project.upper()}


def remove_repo(name: str) -> None:
    with db() as conn:
        conn.execute("delete from repo where name = ?", (name,))


# runs


def new_run(kind: str, repo: str = "", target: str = "") -> int:
    now = time.time()
    with db() as conn:
        cur = conn.execute(
            "insert into run(kind, repo, target, created_at, updated_at) values(?,?,?,?,?)",
            (kind, repo, target, now, now),
        )
        return int(cur.lastrowid or 0)


def update_run(run_id: int, **fields: Any) -> None:
    fields["updated_at"] = time.time()
    columns = ", ".join(f"{k} = ?" for k in fields)
    with db() as conn:
        conn.execute(f"update run set {columns} where id = ?", (*fields.values(), run_id))


def append_log(run_id: int, line: str) -> None:
    with db() as conn:
        conn.execute(
            "update run set log = log || ?, updated_at = ? where id = ?",
            (line.rstrip() + "\n", time.time(), run_id),
        )


def get_run(run_id: int) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("select * from run where id = ?", (run_id,)).fetchone()
        return dict(row) if row else None


def clear_runs() -> int:
    """Delete finished runs (done or failed). Runs still going are kept. Returns how many."""
    with db() as conn:
        return conn.execute("delete from run where status in ('done', 'failed')").rowcount


def runs(limit: int = 50) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute("select * from run order by id desc limit ?", (limit,))
        return [dict(r) for r in rows]
