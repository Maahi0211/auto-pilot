"""Requests to and results from coding agents."""

from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AgentMode(StrEnum):
    ANALYSE = "analyse"
    PLAN = "plan"
    IMPLEMENT = "implement"
    REVIEW = "review"
    REPAIR = "repair"

    @property
    def writes(self) -> bool:
        """Whether the agent may modify files in this mode."""
        return self in (AgentMode.IMPLEMENT, AgentMode.REPAIR)


class ErrorCategory(StrEnum):
    NOT_INSTALLED = "not_installed"
    NOT_AUTHENTICATED = "not_authenticated"
    USAGE_LIMITED = "usage_limited"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    INVALID_OUTPUT = "invalid_output"
    PERMISSION_DENIED = "permission_denied"
    CRASHED = "crashed"
    UNKNOWN = "unknown"


class AuthState(StrEnum):
    SIGNED_IN = "signed_in"
    SIGNED_OUT = "signed_out"
    UNKNOWN = "unknown"


class AgentRequest(_Frozen):
    mode: AgentMode
    prompt: str = Field(min_length=1)
    workspace: Path
    timeout_seconds: float = Field(gt=0)
    output_schema: dict[str, Any] | None = None
    session_id: str | None = None


class AgentEvent(_Frozen):
    type: str = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentResult(_Frozen):
    """Outcome of one agent invocation. `error_category` is None on success."""

    duration_seconds: float = Field(ge=0)
    text: str = ""
    output: dict[str, Any] | None = None
    session_id: str | None = None
    error_category: ErrorCategory | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.error_category is None


class ProviderStatus(_Frozen):
    name: str
    installed: bool
    version: str | None = None
    auth: AuthState = AuthState.UNKNOWN
    detail: str = ""

    @property
    def usable(self) -> bool:
        """Installed and not known to be signed out."""
        return self.installed and self.auth is not AuthState.SIGNED_OUT
