"""Decide whether a finished change may be published (ARCHITECTURE.md sections 19, 20)."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from autopilot_engine.redaction import find_secrets
from autopilot_engine.workspace import Snapshot

# Platform rules. A repository can add to these but never remove one.
DEFAULT_PROTECTED = (
    # automation, agent and platform configuration
    ".github/**", ".gitlab-ci.yml", "**/autopilot.yaml", "**/CLAUDE.md", "**/AGENTS.md",
    "**/.claude/**", "**/.codex/**", "**/.mcp.json", "**/.gitattributes", "**/.gitmodules",
    "**/Dockerfile", "**/docker-compose*.yml",
    # dependencies
    "**/package.json", "**/package-lock.json", "**/pnpm-lock.yaml", "**/yarn.lock",
    "**/pyproject.toml", "**/uv.lock", "**/poetry.lock", "**/requirements*.txt",
    "**/setup.py", "**/go.mod", "**/go.sum", "**/Cargo.toml", "**/Cargo.lock",
    "**/Gemfile", "**/Gemfile.lock", "**/pom.xml", "**/build.gradle*",
    # database migrations and test configuration
    "**/migrations/**", "**/pytest.ini", "**/conftest.py", "**/tox.ini",
    "**/jest.config.*", "**/vitest.config.*",
)  # fmt: skip

TEST_PATHS = ("**/tests/**", "**/test/**", "**/test_*", "**/*_test.*", "**/*.test.*",
              "**/*.spec.*")  # fmt: skip


class Verdict(StrEnum):
    ALLOW = "allow"
    NEEDS_APPROVAL = "needs_approval"
    FORBIDDEN = "forbidden"


@dataclass(frozen=True)
class PolicyResult:
    verdict: Verdict
    reasons: tuple[str, ...] = ()


def matches(path: str, pattern: str) -> bool:
    # Case-insensitive because the default macOS filesystem is.
    candidate = PurePosixPath(path)
    if candidate.full_match(pattern, case_sensitive=False):
        return True
    # `dir/**` also covers a file or link that is itself called `dir`.
    return pattern.endswith("/**") and candidate.full_match(pattern[:-3], case_sensitive=False)


def _added_lines(diff: str) -> str:
    return "\n".join(
        line[1:]
        for line in diff.splitlines()
        if line.startswith("+") and not line.startswith(("+++ b/", '+++ "b/', "+++ /dev/null"))
    )


def evaluate(snapshot: Snapshot, protected_paths: Sequence[str] = ()) -> PolicyResult:
    forbidden = [f"unsafe link or nested repository: {path}" for path in snapshot.unsafe_paths]
    forbidden += [
        f"added lines contain a {name}" for name in find_secrets(_added_lines(snapshot.diff))
    ]
    if forbidden:
        return PolicyResult(Verdict.FORBIDDEN, tuple(forbidden))

    patterns = (*DEFAULT_PROTECTED, *protected_paths)
    reasons = []
    for change in snapshot.changes:
        if any(matches(change.path, pattern) for pattern in patterns):
            reasons.append(f"protected file changed: {change.path}")
        elif change.status == "D" and any(matches(change.path, p) for p in TEST_PATHS):
            reasons.append(f"test deleted: {change.path}")
    if reasons:
        return PolicyResult(Verdict.NEEDS_APPROVAL, tuple(reasons))
    return PolicyResult(Verdict.ALLOW)
