"""The provider interface (ARCHITECTURE.md section 9)."""

from collections.abc import Callable
from typing import Protocol

from autopilot_contracts.agents import AgentEvent, AgentRequest, AgentResult, ProviderStatus

from autopilot_engine.process import CancelToken

EventSink = Callable[[AgentEvent], None]


class CodingAgentProvider(Protocol):
    name: str

    def probe(self) -> ProviderStatus:
        """Report install and sign-in state. Must not raise for a missing or broken CLI."""
        ...

    def run(self, request: AgentRequest, on_event: EventSink, cancel: CancelToken) -> AgentResult:
        """Run one agent invocation. Failures are returned as results, not raised."""
        ...
