"""Execution events and review findings."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class EventEnvelope(BaseModel):
    """One entry in a run's append-only log. `(run_id, seq)` is unique."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str = Field(min_length=1)
    seq: int = Field(ge=1)
    type: str = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)
    at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))


class Severity(StrEnum):
    BLOCKER = "blocker"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class ReviewFinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    severity: Severity
    file: str = Field(min_length=1)
    line: int | None = Field(default=None, ge=1)
    category: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    suggested_fix: str = ""

    @property
    def blocks_publishing(self) -> bool:
        return self.severity in (Severity.BLOCKER, Severity.MAJOR)
