"""A run's append-only event log, redacted before it is written."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from autopilot_contracts.events import EventEnvelope

from autopilot_engine.redaction import redact_value


class EventLog:
    """JSON Lines file with gap-free sequence numbers that continue after a restart."""

    def __init__(
        self,
        run_id: str,
        path: Path,
        listener: Callable[[EventEnvelope], None] | None = None,
    ) -> None:
        self.run_id = run_id
        self.path = path
        self._listener = listener
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._repair()
        self._seq = max((event.seq for event in self.read()), default=0)

    def _repair(self) -> None:
        # A crash can leave a half-written last line, which would corrupt the next one.
        if self.path.exists():
            data = self.path.read_bytes()
            if data and not data.endswith(b"\n"):
                self.path.write_bytes(data[: data.rfind(b"\n") + 1])

    def emit(self, type: str, payload: dict[str, Any] | None = None) -> EventEnvelope:
        with self._lock:
            self._seq += 1
            event = EventEnvelope(
                run_id=self.run_id,
                seq=self._seq,
                type=type,
                payload=redact_value(payload or {}),
            )
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(event.model_dump_json() + "\n")
        if self._listener:
            self._listener(event)
        return event

    def read(self) -> list[EventEnvelope]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [EventEnvelope.model_validate_json(line) for line in lines if line]
