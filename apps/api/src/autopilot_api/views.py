"""What the API returns. Nothing here may include a token or a hash of one."""

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from autopilot_api import models as m
from autopilot_api.services import pending_approval


def dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def repository(row: m.Repository) -> dict[str, Any]:
    return {
        "id": row.id,
        "full_name": row.full_name,
        "default_branch": row.default_branch,
        "jira_project_key": row.jira_project_key,
        "review_status": row.review_status,
        "config_yaml": row.config_yaml,
    }


def task(session: Session, row: m.Task) -> dict[str, Any]:
    latest = session.scalar(
        select(m.Run).where(m.Run.task_id == row.id).order_by(m.Run.id.desc()).limit(1)
    )
    return {
        "key": row.jira_key,
        "title": row.title,
        "state": row.state,
        "jira_status": row.jira_status,
        "priority": row.priority,
        "assignee": row.assignee,
        "url": row.url,
        "repository": row.repository.full_name,
        "latest_run": run(latest) if latest else None,
    }


def run(row: m.Run) -> dict[str, Any]:
    return {
        "id": row.public_id,
        "task_key": row.task.jira_key,
        "title": row.title,
        "repository": row.task.repository.full_name,
        "status": row.status,
        "step": row.step,
        "detail": row.detail,
        "cancel_requested": row.cancel_requested,
        "retry_of": f"RUN-{row.retry_of}" if row.retry_of else None,
        "pr_url": row.pr_url,
        "pr_state": row.pr_state,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def run_detail(session: Session, row: m.Run) -> dict[str, Any]:
    approval = pending_approval(session, row) if row.status == "awaiting_approval" else None
    artifacts = session.scalars(select(m.Artifact).where(m.Artifact.run_id == row.id))
    outbox = session.scalars(
        select(m.Outbox).where(
            m.Outbox.dedupe_key.in_([f"comment:{row.id}", f"transition:{row.id}"])
        )
    )
    return run(row) | {
        "description": row.description,
        "approval": approval
        and {
            "kind": approval.kind,
            "hash": approval.content_hash,
            "content": approval.content,
        },
        "artifacts": {item.name: item.content for item in artifacts},
        "jira_updates": [
            {"kind": item.kind, "sent": item.sent_at is not None, "error": item.error}
            for item in outbox
        ],
    }


def events(session: Session, run_id: int, after: int = 0) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.Event)
        .where(m.Event.run_id == run_id, m.Event.seq > after)
        .order_by(m.Event.seq)
        .limit(1000)
    )
    return [
        {"seq": e.seq, "type": e.type, "payload": e.payload, "at": e.at.isoformat()} for e in rows
    ]
