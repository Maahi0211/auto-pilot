"""Schema for a repository's `autopilot.yaml`."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProviderName = Literal["claude", "codex"]

BRANCH_NAMESPACE = "autopilot/"
# Must start with a letter or digit so it can never be read as a command-line option.
IMAGE_PATTERN = re.compile(r"[a-z0-9][A-Za-z0-9._/:@-]*")


class _Section(BaseModel):
    # Unknown keys are errors so that a typo cannot silently disable a safeguard.
    model_config = ConfigDict(frozen=True, extra="forbid")


class Project(_Section):
    name: str = Field(min_length=1)
    repository: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
    default_branch: str = Field(default="main", min_length=1)


class Jira(_Section):
    project_key: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")


class Agents(_Section):
    analysis: ProviderName = "claude"
    planning: ProviderName = "claude"
    implementation: ProviderName = "claude"
    review: ProviderName = "claude"
    repair: ProviderName = "claude"


class Execution(_Section):
    timeout_minutes: int = Field(default=30, ge=1, le=240)
    max_retries: int = Field(default=3, ge=0, le=10)
    max_parallel_tasks: int = Field(default=1, ge=1, le=8)


class Validation(_Section):
    # Dependency installation. Runs with network access, on the base commit only.
    setup: tuple[str, ...] = ()
    commands: tuple[str, ...] = ()
    image: str | None = Field(default=None, pattern=rf"^{IMAGE_PATTERN.pattern}$")


class PullRequest(_Section):
    draft: bool = True
    # Only `true` is accepted: Auto-Pilot never merges.
    require_human_merge: Literal[True] = True
    branch_prefix: str = BRANCH_NAMESPACE

    @field_validator("branch_prefix")
    @classmethod
    def _inside_namespace(cls, value: str) -> str:
        if not value.startswith(BRANCH_NAMESPACE) or ".." in value:
            raise ValueError(f"branch_prefix must start with '{BRANCH_NAMESPACE}'")
        return value


class Security(_Section):
    protected_paths: tuple[str, ...] = ()


class Automation(_Section):
    enabled: bool = False
    minimum_eligibility_score: int = Field(default=85, ge=0, le=100)
    max_tasks_per_day: int = Field(default=5, ge=0, le=100)


class RepositoryConfig(_Section):
    version: Literal[1]
    project: Project
    jira: Jira | None = None
    agents: Agents = Agents()
    execution: Execution = Execution()
    validation: Validation = Validation()
    pull_request: PullRequest = PullRequest()
    security: Security = Security()
    automation: Automation = Automation()
