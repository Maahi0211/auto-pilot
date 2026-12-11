"""Start and resume one implementation run, with checkpoints in SQLite (ADR-0006).

Layout under `home`:

    checkpoints.db
    runs/<run_id>/{run.json, repo.git, workspace, prepared, artifacts, events.jsonl}
"""

import json
import os
import sqlite3
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from autopilot_contracts.config import RepositoryConfig
from autopilot_contracts.events import EventEnvelope
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command, StateSnapshot

from autopilot_engine.config import ConfigError, parse_config
from autopilot_engine.docker import DockerError
from autopilot_engine.events import EventLog
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import CodingAgentProvider
from autopilot_engine.validation import ValidationError, Validator
from autopilot_engine.workflow.implementation import (
    Cancelled,
    Context,
    ProviderLimited,
    ValidatorLike,
    build_graph,
)
from autopilot_engine.workspace import Workspace, WorkspaceError, WorkspaceManager

ValidatorFactory = Callable[[Workspace, RepositoryConfig, CancelToken], ValidatorLike]
GraphInput = Callable[[StateSnapshot], Any]


@dataclass(frozen=True)
class Result:
    run_id: str
    outcome: str  # ready_to_publish, awaiting_approval, needs_clarification, rejected,
    #               failed, parked or cancelled
    detail: str = ""
    approval: dict[str, Any] | None = None
    artifacts: Path | None = None
    tree: str | None = None  # the validated tree, when ready to publish


@dataclass(frozen=True)
class Decision:
    decision: str  # approve, reject or revise
    content_hash: str  # which plan or diff the person looked at
    comment: str = ""

    def command(self) -> Command[Any]:
        reply = {"decision": self.decision, "hash": self.content_hash, "comment": self.comment}
        return Command(resume=reply)


class ImplementationRunner:
    def __init__(
        self,
        home: Path,
        providers: Mapping[str, CodingAgentProvider],
        validator_factory: ValidatorFactory = Validator,
        *,
        require_plan_approval: bool = True,
        on_event: Callable[[EventEnvelope], None] | None = None,
        cancel: CancelToken | None = None,
        fallback_config: str | None = None,
    ) -> None:
        """`fallback_config` is used only if the base commit has no `autopilot.yaml`."""
        self.home = home.resolve()
        self._providers = providers
        self._validator_factory = validator_factory
        self._require_plan_approval = require_plan_approval
        self._on_event = on_event
        self._fallback_config = fallback_config
        self.cancel = cancel or CancelToken()
        self._workspaces = WorkspaceManager(self.home / "runs")

    def start(
        self,
        run_id: str,
        source: str,
        title: str,
        description: str = "",
        base_ref: str = "HEAD",
        git_env: dict[str, str] | None = None,
    ) -> Result:
        self._create(run_id, source, base_ref, git_env)
        return self._drive(run_id, lambda _: {"title": title, "description": description})

    def decide(self, run_id: str, decision: str, content_hash: str, comment: str = "") -> Result:
        """Answer a pending approval."""
        command = Decision(decision, content_hash, comment).command()
        return self._drive(run_id, lambda _: command)

    def resume(self, run_id: str) -> Result:
        """Continue after a crash or a usage limit."""
        return self._drive(run_id, lambda _: None)

    def execute(
        self,
        run_id: str,
        source: str,
        title: str,
        description: str = "",
        base_ref: str = "HEAD",
        git_env: dict[str, str] | None = None,
        decision: Decision | None = None,
    ) -> Result:
        """Start or continue a run, whichever its state on disk calls for.

        Safe to call again for the same job after a crash at any point.
        """
        if not (self.home / "runs" / run_id / "run.json").exists():
            if decision:
                raise WorkspaceError("the workspace for this run is no longer on this runner")
            self._workspaces.remove(run_id)  # a clone that was interrupted
            self._create(run_id, source, base_ref, git_env)

        def choose(state: StateSnapshot) -> Any:
            if not state.values:
                return {"title": title, "description": description}
            if decision and state.interrupts:
                return decision.command()
            return None

        return self._drive(run_id, choose)

    def workspace(self, run_id: str) -> Workspace:
        try:
            record = json.loads((self.home / "runs" / run_id / "run.json").read_text())
            return self._workspaces.open(run_id, record["base_sha"])
        except (OSError, ValueError, KeyError) as exc:
            raise WorkspaceError(f"run {run_id} cannot be resumed: {exc}") from exc

    def config(self, workspace: Workspace) -> RepositoryConfig:
        text = workspace.read_base_file("autopilot.yaml") or self._fallback_config
        if text is None:
            raise ConfigError("the repository has no autopilot.yaml")
        return parse_config(text)

    def _create(
        self, run_id: str, source: str, base_ref: str, git_env: dict[str, str] | None
    ) -> None:
        workspace = self._workspaces.create(run_id, source, base_ref, git_env)
        record = {"base_sha": workspace.base_sha}
        (workspace.run_dir / "run.json").write_text(json.dumps(record))

    @contextmanager
    def _checkpointer(self) -> Iterator[SqliteSaver]:
        self.home.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.home / "checkpoints.db", check_same_thread=False)
        try:
            yield SqliteSaver(connection)
        finally:
            connection.close()

    def _drive(self, run_id: str, choose: GraphInput) -> Result:
        # Ticket and code content must not be traced to a third-party service because
        # of a variable that happens to be set in the user's shell.
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ["LANGCHAIN_TRACING_V2"] = "false"

        workspace = self.workspace(run_id)
        events = EventLog(run_id, workspace.run_dir / "events.jsonl", self._on_event)
        artifacts = workspace.run_dir / "artifacts"

        def result(
            outcome: str, detail: str = "", approval: dict[str, Any] | None = None
        ) -> Result:
            events.emit("outcome", {"outcome": outcome, "detail": detail})
            return Result(run_id, outcome, detail, approval, artifacts)

        try:
            config = self.config(workspace)
            context = Context(
                workspace=workspace,
                config=config,
                providers=self._providers,
                validator=self._validator_factory(workspace, config, self.cancel),
                events=events,
                artifacts=artifacts,
                cancel=self.cancel,
                require_plan_approval=self._require_plan_approval,
            )
            with self._checkpointer() as checkpointer:
                graph = build_graph(context).compile(checkpointer=checkpointer)
                options: Any = {"configurable": {"thread_id": run_id}, "recursion_limit": 100}
                # "sync": each checkpoint is on disk before the next step begins.
                graph.invoke(choose(graph.get_state(options)), options, durability="sync")
                snapshot = graph.get_state(options)
        except ProviderLimited as exc:
            return result("parked", str(exc))
        except Cancelled:
            return result("cancelled")
        except ConfigError as exc:
            return result("needs_clarification", str(exc))
        except (ValidationError, DockerError, WorkspaceError) as exc:
            return result("failed", str(exc))

        if snapshot.interrupts:
            return result("awaiting_approval", approval=snapshot.interrupts[0].value)
        outcome = snapshot.values.get("outcome", "failed")
        done = result(outcome, snapshot.values.get("detail", ""))
        if outcome == "ready_to_publish":
            return replace(done, tree=snapshot.values["tree"])
        return done
