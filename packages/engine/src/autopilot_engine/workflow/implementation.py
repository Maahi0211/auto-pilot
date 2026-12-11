"""The implementation graph (ARCHITECTURE.md section 8), up to a publishable tree.

Publishing is a later task (AP-0032): a successful run ends as `ready_to_publish`.

State holds only JSON-friendly values. Nodes that run the agent first reset the
workspace to the last recorded tree, so repeating one after a crash is safe. Approval
nodes do nothing but `interrupt()`, because LangGraph re-runs them from the top.
"""

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, TypedDict, cast

from autopilot_contracts.agents import (
    AgentEvent,
    AgentMode,
    AgentRequest,
    AgentResult,
    ErrorCategory,
)
from autopilot_contracts.config import RepositoryConfig
from autopilot_contracts.events import ReviewFinding, Severity
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import ValidationError as SchemaError

from autopilot_engine import prompts
from autopilot_engine.events import EventLog
from autopilot_engine.policies import Verdict, evaluate
from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import CodingAgentProvider
from autopilot_engine.validation import Report
from autopilot_engine.workspace import Snapshot, Workspace

MAX_REVIEW_DIFF = 150_000
_GUIDANCE_FILES = ("CLAUDE.md", "AGENTS.md")

ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "eligible": {"type": "boolean"},
        "reason": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["eligible", "reason", "questions"],
    "additionalProperties": False,
}

REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": [s.value for s in Severity]},
                    "file": {"type": "string"},
                    "line": {"type": ["integer", "null"]},
                    "category": {"type": "string"},
                    "explanation": {"type": "string"},
                    "suggested_fix": {"type": "string"},
                },
                "required": ["severity", "file", "category", "explanation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["findings"],
    "additionalProperties": False,
}


class State(TypedDict, total=False):
    title: str
    description: str
    tree: str  # last recorded workspace tree
    plan: str
    plan_hash: str
    feedback: str  # human comment on a plan or diff
    problems: str  # why the last attempt was not good enough
    attempts: int  # repairs used
    extra_attempts: int  # granted by human revisions
    validation: dict[str, Any]
    findings: list[dict[str, Any]]
    policy_reasons: list[str]
    decision: str
    outcome: str
    detail: str


class ProviderLimited(RuntimeError):
    """Raised so the checkpoint stays before this node and the run can resume later."""


class Cancelled(RuntimeError):
    pass


class ValidatorLike(Protocol):
    def prepare(self) -> None: ...
    def validate(self, tree: str) -> Report: ...


@dataclass
class Context:
    """Live objects a run needs. Never stored in checkpoints."""

    workspace: Workspace
    config: RepositoryConfig
    providers: Mapping[str, CodingAgentProvider]
    validator: ValidatorLike
    events: EventLog
    artifacts: Path
    cancel: CancelToken
    require_plan_approval: bool = True


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class _Nodes:
    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx

    # helpers

    def _artifact(self, name: str, content: str) -> None:
        self.ctx.artifacts.mkdir(parents=True, exist_ok=True)
        (self.ctx.artifacts / name).write_text(content, encoding="utf-8")

    def _task(self, state: State) -> str:
        return prompts.untrusted("Task", f"{state['title']}\n\n{state.get('description', '')}")

    def _guidance(self) -> str:
        # Read from the base commit: the agent cannot rewrite its own instructions.
        parts = (self.ctx.workspace.read_base_file(name) for name in _GUIDANCE_FILES)
        return prompts.untrusted("Repository guidance", "\n\n".join(filter(None, parts)))

    def _agent(
        self,
        stage: str,
        mode: AgentMode,
        prompt: str,
        schema: dict[str, Any] | None = None,
    ) -> AgentResult:
        name = getattr(self.ctx.config.agents, stage)
        provider = self.ctx.providers.get(name)
        if provider is None:
            return AgentResult(
                duration_seconds=0,
                error_category=ErrorCategory.NOT_INSTALLED,
                detail=f"provider {name} is not available on this runner",
            )
        request = AgentRequest(
            mode=mode,
            prompt=prompt,
            workspace=self.ctx.workspace.path,
            timeout_seconds=self.ctx.config.execution.timeout_minutes * 60,
            output_schema=schema,
        )

        root = f"{self.ctx.workspace.path}/"

        def record(event: AgentEvent) -> None:
            # Short paths: the workspace prefix says nothing and fills the log.
            payload = {
                key: value.removeprefix(root) if isinstance(value, str) else value
                for key, value in event.payload.items()
                if value is not None
            }
            self.ctx.events.emit(f"agent.{event.type}", payload)

        result = provider.run(request, record, self.ctx.cancel)
        if result.error_category is ErrorCategory.USAGE_LIMITED:
            raise ProviderLimited(result.detail or f"{name} reached its usage limit")
        if result.error_category is ErrorCategory.CANCELLED:
            raise Cancelled()
        return result

    @staticmethod
    def _agent_failed(result: AgentResult) -> State:
        assert result.error_category is not None
        return {"outcome": "failed", "detail": f"{result.error_category}: {result.detail}"}

    # nodes

    def baseline(self, state: State) -> State:
        self.ctx.validator.prepare()
        tree = self.ctx.workspace.snapshot().tree
        report = self.ctx.validator.validate(tree)
        self._artifact("baseline.json", json.dumps(report.as_dict(), indent=2))
        if not report.passed:
            return {
                "outcome": "failed",
                "detail": f"validation already fails before any change:\n{report.failure_text()}",
            }
        return {"tree": tree, "attempts": 0, "extra_attempts": 0}

    def analyse(self, state: State) -> State:
        self.ctx.workspace.reset(state["tree"])
        prompt = prompts.render("analyse", task=self._task(state), guidance=self._guidance())
        result = self._agent("analysis", AgentMode.ANALYSE, prompt, ANALYSIS_SCHEMA)
        if not result.ok:
            return self._agent_failed(result)
        output = result.output or {}
        if output.get("eligible") is not True:
            questions = "\n".join(f"- {q}" for q in output.get("questions", []))
            return {
                "outcome": "needs_clarification",
                "detail": f"{output.get('reason', '')}\n{questions}".strip(),
            }
        return {}

    def plan(self, state: State) -> State:
        self.ctx.workspace.reset(state["tree"])
        feedback = ""
        if state.get("feedback"):
            previous = prompts.untrusted("Previous plan", state.get("plan", ""))
            comment = prompts.untrusted("Reviewer's requested changes", state["feedback"])
            feedback = f"{previous}\n\n{comment}"
        prompt = prompts.render(
            "plan", task=self._task(state), guidance=self._guidance(), feedback=feedback
        )
        result = self._agent("planning", AgentMode.PLAN, prompt)
        if not result.ok:
            return self._agent_failed(result)
        if not result.text.strip():
            return {"outcome": "failed", "detail": "the agent returned an empty plan"}
        self._artifact("plan.md", result.text)
        return {"plan": result.text, "plan_hash": _hash(result.text), "feedback": ""}

    def approve_plan(self, state: State) -> State:
        reply = interrupt({"kind": "plan", "hash": state["plan_hash"], "plan": state["plan"]})
        return self._decision(reply, state["plan_hash"])

    @staticmethod
    def _decision(reply: Any, expected_hash: str) -> State:
        # A decision about different content, or an unknown one, asks again.
        if not isinstance(reply, dict) or reply.get("hash") != expected_hash:
            return {"decision": "stale"}
        match reply.get("decision"):
            case "approve":
                return {"decision": "approve"}
            case "reject":
                return {"decision": "reject", "outcome": "rejected"}
            case "revise" if str(reply.get("comment", "")).strip():
                return {"decision": "revise", "feedback": str(reply["comment"])}
        return {"decision": "stale"}

    def _change(self, state: State, stage: str, mode: AgentMode, prompt: str) -> State:
        self.ctx.workspace.reset(state["tree"])
        result = self._agent(stage, mode, prompt)
        if not result.ok:
            return self._agent_failed(result)
        return {"tree": self.ctx.workspace.snapshot().tree, "problems": ""}

    def implement(self, state: State) -> State:
        prompt = prompts.render(
            "implement",
            task=self._task(state),
            plan=prompts.untrusted("Plan", state.get("plan", "")),
            guidance=self._guidance(),
        )
        return self._change(state, "implementation", AgentMode.IMPLEMENT, prompt)

    def repair(self, state: State) -> State:
        problems = state.get("problems") or ""
        if state.get("feedback"):
            problems += "\n\n" + prompts.untrusted(
                "Reviewer's requested changes", state["feedback"]
            )
        prompt = prompts.render(
            "repair",
            task=self._task(state),
            plan=prompts.untrusted("Plan", state.get("plan", "")),
            problems=problems.strip(),
            guidance=self._guidance(),
        )
        update = self._change(state, "repair", AgentMode.REPAIR, prompt)
        return {**update, "attempts": state.get("attempts", 0) + 1, "feedback": ""}

    def _snapshot_for(self, tree: str) -> Snapshot:
        self.ctx.workspace.reset(tree)
        return self.ctx.workspace.snapshot()

    def validate(self, state: State) -> State:
        snapshot = self._snapshot_for(state["tree"])
        if not snapshot.changes:
            return self._retry_or_fail(state, "No files were changed.")
        verdict = evaluate(snapshot, self.ctx.config.security.protected_paths)
        if verdict.verdict is Verdict.FORBIDDEN:
            # Checked before running anything, and not offered for repair or approval.
            return {"outcome": "failed", "detail": "; ".join(verdict.reasons)}
        report = self.ctx.validator.validate(snapshot.tree)
        self._artifact(f"validation-{state.get('attempts', 0)}.json",
                       json.dumps(report.as_dict(), indent=2))  # fmt: skip
        self.ctx.events.emit("validation", {"passed": report.passed})
        update: State = {"validation": report.as_dict()}
        if report.passed:
            return update
        failure = prompts.untrusted("Failing validation output", report.failure_text())
        return {**update, **self._retry_or_fail(state, failure)}

    def _retry_or_fail(self, state: State, problems: str) -> State:
        budget = self.ctx.config.execution.max_retries + state.get("extra_attempts", 0)
        if state.get("attempts", 0) < budget:
            return {"problems": problems}
        return {"outcome": "failed", "detail": f"repair limit reached:\n{problems}"}

    def review(self, state: State) -> State:
        snapshot = self._snapshot_for(state["tree"])
        if len(snapshot.diff) > MAX_REVIEW_DIFF:
            # Reviewing part of a change would let the rest through unseen.
            return {"outcome": "failed", "detail": "the change is too large to review"}
        prompt = prompts.render(
            "review",
            task=self._task(state),
            guidance=self._guidance(),
            diff=prompts.untrusted("Change", snapshot.diff, MAX_REVIEW_DIFF),
        )
        result = self._agent("review", AgentMode.REVIEW, prompt, REVIEW_SCHEMA)
        if not result.ok:
            return self._agent_failed(result)
        try:
            findings = [
                ReviewFinding.model_validate({k: v for k, v in item.items() if v is not None})
                for item in (result.output or {})["findings"]
            ]
        except (KeyError, TypeError, AttributeError, SchemaError) as exc:
            return {"outcome": "failed", "detail": f"unreadable review: {exc}"}
        dumped = [finding.model_dump(mode="json") for finding in findings]
        self._artifact(f"review-{state.get('attempts', 0)}.json", json.dumps(dumped, indent=2))
        self.ctx.events.emit("review", {"findings": dumped})
        blocking = [f for f in findings if f.blocks_publishing]
        if not blocking:
            return {"findings": dumped}
        text = "\n".join(
            f"- [{f.severity}] {f.file}:{f.line or '?'} {f.explanation} {f.suggested_fix}"
            for f in blocking
        )
        problems = prompts.untrusted("Review findings", text)
        return {"findings": dumped, **self._retry_or_fail(state, problems)}

    def policy(self, state: State) -> State:
        snapshot = self._snapshot_for(state["tree"])
        result = evaluate(snapshot, self.ctx.config.security.protected_paths)
        self.ctx.events.emit("policy", {"verdict": result.verdict, "reasons": result.reasons})
        if result.verdict is Verdict.FORBIDDEN:
            return {"outcome": "failed", "detail": "; ".join(result.reasons)}
        needs = result.verdict is Verdict.NEEDS_APPROVAL
        if needs:
            self._artifact("change.patch", snapshot.diff)  # so a person can read it first
        return {"policy_reasons": list(result.reasons) if needs else [], "decision": ""}

    def approve_diff(self, state: State) -> State:
        reply = interrupt(
            {"kind": "diff", "hash": state["tree"], "reasons": state["policy_reasons"]}
        )
        update = self._decision(reply, state["tree"])
        if update["decision"] == "revise":
            update["extra_attempts"] = state.get("extra_attempts", 0) + 1
            update["problems"] = ""
        return update

    def finish(self, state: State) -> State:
        snapshot = self._snapshot_for(state["tree"])
        self._artifact("change.patch", snapshot.diff)
        return {"outcome": "ready_to_publish", "detail": ""}


def _unless_done(next_node: str) -> Callable[[State], str]:
    return lambda state: END if state.get("outcome") else next_node


def build_graph(ctx: Context) -> StateGraph[State]:
    nodes = _Nodes(ctx)
    graph: StateGraph[State] = StateGraph(State)

    def guarded(function: Callable[[State], State], name: str) -> Callable[[State], State]:
        def run(state: State) -> State:
            if ctx.cancel.cancelled:
                raise Cancelled()
            ctx.events.emit("step", {"node": name})
            return function(state)

        return run

    for name in ("baseline", "analyse", "plan", "implement", "validate", "review", "repair",
                 "policy", "finish"):  # fmt: skip
        # LangGraph's overloads do not accept a plain callable type.
        graph.add_node(name, cast(Any, guarded(getattr(nodes, name), name)))
    graph.add_node("approve_plan", nodes.approve_plan)
    graph.add_node("approve_diff", nodes.approve_diff)

    def after_plan(state: State) -> str:
        if state.get("outcome"):
            return END
        return "approve_plan" if ctx.require_plan_approval else "implement"

    def after_plan_decision(state: State) -> str:
        routes = {"approve": "implement", "revise": "plan", "reject": END}
        return routes.get(state["decision"], "approve_plan")

    def after_validate(state: State) -> str:
        if state.get("outcome"):
            return END
        return "repair" if state.get("problems") else "review"

    def after_review(state: State) -> str:
        if state.get("outcome"):
            return END
        return "repair" if state.get("problems") else "policy"

    def after_policy(state: State) -> str:
        if state.get("outcome"):
            return END
        return "approve_diff" if state.get("policy_reasons") else "finish"

    def after_diff_decision(state: State) -> str:
        routes = {"approve": "finish", "revise": "repair", "reject": END}
        return routes.get(state["decision"], "approve_diff")

    graph.add_edge(START, "baseline")
    graph.add_conditional_edges("baseline", _unless_done("analyse"))
    graph.add_conditional_edges("analyse", _unless_done("plan"))
    graph.add_conditional_edges("plan", after_plan)
    graph.add_conditional_edges("approve_plan", after_plan_decision)
    graph.add_conditional_edges("implement", _unless_done("validate"))
    graph.add_conditional_edges("repair", _unless_done("validate"))
    graph.add_conditional_edges("validate", after_validate)
    graph.add_conditional_edges("review", after_review)
    graph.add_conditional_edges("policy", after_policy)
    graph.add_conditional_edges("approve_diff", after_diff_decision)
    graph.add_edge("finish", END)
    return graph
