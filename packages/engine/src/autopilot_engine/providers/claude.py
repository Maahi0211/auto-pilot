"""Claude Code adapter, using the profile verified by AP-0004."""

import json
import time
from collections.abc import Mapping
from typing import Any

from autopilot_contracts.agents import (
    AgentEvent,
    AgentMode,
    AgentRequest,
    AgentResult,
    ErrorCategory,
    ProviderStatus,
)

from autopilot_engine.process import CancelToken, Ending, ProcessResult, run_process, scrubbed_env
from autopilot_engine.providers.base import EventSink
from autopilot_engine.providers.probe import probe_cli

READ_TOOLS = ("Read", "Glob", "Grep")
WRITE_TOOLS = (*READ_TOOLS, "Edit", "Write")
# Added by Claude Code itself when --json-schema is given.
_SCHEMA_TOOL = "StructuredOutput"
_DETAIL_LIMIT = 500


def build_argv(executable: str, request: AgentRequest, model: str | None = None) -> list[str]:
    """The prompt is deliberately absent: it is passed on stdin."""
    tools = WRITE_TOOLS if request.mode.writes else READ_TOOLS
    argv = [
        executable,
        "-p",
        "--restricted",
        "--strict-mcp-config",
        "--permission-prompts", "none",
        "--no-session-persistence",
        "--output-format", "stream-json",
        "--verbose",
        "--tools", ",".join(tools),
    ]  # fmt: skip
    if request.mode.writes:
        argv += ["--permission-mode", "acceptEdits"]
    if request.output_schema is not None:
        argv += ["--json-schema", json.dumps(request.output_schema)]
    if model:
        argv += ["--model", model]
    return argv


class _LinkedCancel(CancelToken):
    """Cancelled by the caller or by the adapter, without affecting the caller's token."""

    def __init__(self, outer: CancelToken) -> None:
        super().__init__()
        self._outer = outer

    @property
    def cancelled(self) -> bool:
        return super().cancelled or self._outer.cancelled


class _Stream:
    """Turns stream-json lines into events and remembers what matters for the result."""

    def __init__(self, mode: AgentMode, on_event: EventSink, abort: CancelToken) -> None:
        self._allowed = set(WRITE_TOOLS if mode.writes else READ_TOOLS) | {_SCHEMA_TOOL}
        self._emit = on_event
        self._abort = abort
        self.result: dict[str, Any] | None = None
        self.violation = ""
        self.rate_limited = False
        self.initialised = False

    def line(self, line: str) -> None:
        try:
            event = json.loads(line)
        except ValueError:
            return
        if not isinstance(event, dict):
            return
        match event.get("type"):
            case "system" if event.get("subtype") == "init":
                self._init(event)
            case "assistant" | "user":
                self._message(event)
            case "rate_limit_event":
                info = event.get("rate_limit_info") or {}
                self.rate_limited = info.get("status") == "rejected"
                payload = {"status": info.get("status"), "resets_at": info.get("resetsAt")}
                self._emit(AgentEvent(type="rate_limit", payload=payload))
            case "result":
                self.result = event

    def _init(self, event: dict[str, Any]) -> None:
        # Check what was actually granted, in case a new version changes what flags mean.
        self.initialised = True
        extra = sorted(set(event.get("tools") or []) - self._allowed)
        servers = event.get("mcp_servers") or []
        if extra or servers:
            self.violation = f"unexpected tools {extra} or MCP servers ({len(servers)})"
            self._abort.cancel()

    def _message(self, event: dict[str, Any]) -> None:
        content = (event.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                self._emit(AgentEvent(type="text", payload={"text": block.get("text", "")}))
            elif block.get("type") == "tool_use":
                inputs = block.get("input") or {}
                # File names only. File contents stay out of the event log.
                payload = {"name": block.get("name"), "path": inputs.get("file_path")}
                self._emit(AgentEvent(type="tool_use", payload=payload))
            elif block.get("type") == "tool_result" and block.get("is_error"):
                self._emit(AgentEvent(type="tool_error"))


def _classify(
    request: AgentRequest, stream: _Stream, process: ProcessResult
) -> tuple[ErrorCategory | None, str]:
    # Order matters: a killed run still emits a "success" result with partial output.
    if stream.violation:
        return ErrorCategory.PERMISSION_DENIED, stream.violation
    if process.ending is Ending.CANCELLED:
        return ErrorCategory.CANCELLED, ""
    if process.ending is Ending.TIMED_OUT:
        return ErrorCategory.TIMEOUT, ""

    result = stream.result
    stderr = process.stderr.strip()[:_DETAIL_LIMIT]
    status = result.get("api_error_status") if result else None
    if result is None or process.returncode != 0 or result.get("is_error") is not False:
        detail = str(result.get("result", ""))[:_DETAIL_LIMIT] if result else stderr
        if stream.rate_limited or status == 429:
            return ErrorCategory.USAGE_LIMITED, detail
        if status in (401, 403) or "/login" in detail:
            return ErrorCategory.NOT_AUTHENTICATED, detail
        if result is None:
            return ErrorCategory.CRASHED, detail or f"exit code {process.returncode}"
        return ErrorCategory.UNKNOWN, detail or f"exit code {process.returncode}"
    if not stream.initialised:
        return ErrorCategory.PERMISSION_DENIED, "could not confirm which tools were granted"
    if request.output_schema is not None and not isinstance(result.get("structured_output"), dict):
        return ErrorCategory.INVALID_OUTPUT, "no structured output was returned"
    return None, ""


class ClaudeCodeProvider:
    name = "claude"

    def __init__(
        self,
        executable: str = "claude",
        model: str | None = None,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self._executable = executable
        self._model = model
        self._env = env

    def probe(self) -> ProviderStatus:
        return probe_cli("claude", self._env)

    def run(self, request: AgentRequest, on_event: EventSink, cancel: CancelToken) -> AgentResult:
        started = time.monotonic()

        def failure(category: ErrorCategory, detail: str = "") -> AgentResult:
            on_event(AgentEvent(type="finished", payload={"error": category.value}))
            return AgentResult(
                duration_seconds=time.monotonic() - started,
                error_category=category,
                detail=detail,
            )

        on_event(AgentEvent(type="started", payload={"mode": request.mode.value}))
        if request.session_id is not None:
            return failure(ErrorCategory.UNKNOWN, "resuming a session is not supported yet")
        if cancel.cancelled:
            return failure(ErrorCategory.CANCELLED)

        abort = _LinkedCancel(cancel)
        stream = _Stream(request.mode, on_event, abort)
        try:
            process = run_process(
                build_argv(self._executable, request, self._model),
                cwd=request.workspace,
                stdin=request.prompt,
                env=scrubbed_env() if self._env is None else self._env,
                timeout_seconds=request.timeout_seconds,
                cancel=abort,
                on_stdout_line=stream.line,
            )
        except FileNotFoundError as exc:
            missing_cli = exc.filename == self._executable
            kind = ErrorCategory.NOT_INSTALLED if missing_cli else ErrorCategory.CRASHED
            return failure(kind, str(exc))

        category, detail = _classify(request, stream, process)
        result = stream.result or {}
        if category is not None:
            return failure(category, detail)
        on_event(AgentEvent(type="finished"))
        return AgentResult(
            duration_seconds=time.monotonic() - started,
            text=str(result.get("result", "")),
            output=result.get("structured_output"),
        )
