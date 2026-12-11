"""A scripted provider for tests. It never calls a model."""

import time
from enum import StrEnum

from autopilot_contracts.agents import (
    AgentEvent,
    AgentRequest,
    AgentResult,
    AuthState,
    ErrorCategory,
    ProviderStatus,
)

from autopilot_engine.process import CancelToken
from autopilot_engine.providers.base import EventSink


class Scenario(StrEnum):
    SUCCESS = "success"
    INVALID_OUTPUT = "invalid_output"
    USAGE_LIMIT = "usage_limit"
    HANG = "hang"
    CRASH = "crash"


class FakeProvider:
    name = "fake"

    def __init__(self, scenario: Scenario = Scenario.SUCCESS) -> None:
        self.scenario = scenario

    def probe(self) -> ProviderStatus:
        return ProviderStatus(name=self.name, installed=True, version="0", auth=AuthState.SIGNED_IN)

    def run(self, request: AgentRequest, on_event: EventSink, cancel: CancelToken) -> AgentResult:
        started = time.monotonic()
        on_event(AgentEvent(type="started", payload={"mode": request.mode.value}))

        def finish(category: ErrorCategory | None = None, text: str = "") -> AgentResult:
            on_event(AgentEvent(type="finished"))
            return AgentResult(
                duration_seconds=time.monotonic() - started,
                error_category=category,
                text=text,
            )

        if cancel.cancelled:
            return finish(ErrorCategory.CANCELLED)
        match self.scenario:
            case Scenario.SUCCESS:
                return finish(text="done")
            case Scenario.INVALID_OUTPUT:
                return finish(ErrorCategory.INVALID_OUTPUT, text="not json")
            case Scenario.USAGE_LIMIT:
                return finish(ErrorCategory.USAGE_LIMITED)
            case Scenario.CRASH:
                return finish(ErrorCategory.CRASHED)
            case Scenario.HANG:
                while time.monotonic() - started < request.timeout_seconds:
                    if cancel.cancelled:
                        return finish(ErrorCategory.CANCELLED)
                    time.sleep(0.01)
                return finish(ErrorCategory.TIMEOUT)
