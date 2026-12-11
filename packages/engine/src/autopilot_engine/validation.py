"""Deterministic validation of a recorded git tree.

Dependencies are installed once, with network access, from the **base** commit only.
Each candidate tree is then tested without network on top of those installed files.
Setup commands must install into the project folder (for example `.venv`,
`node_modules`): the rest of the container filesystem is read-only.
"""

import os
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from autopilot_contracts.config import RepositoryConfig

from autopilot_engine.docker import ensure_image
from autopilot_engine.process import CancelToken
from autopilot_engine.redaction import redact
from autopilot_engine.sandbox import CommandResult, run_in
from autopilot_engine.workspace import Workspace

_OUTPUT_TAIL = 4000


class ValidationError(RuntimeError):
    """Validation could not be carried out. This is not a verdict on the code."""


@dataclass(frozen=True)
class CommandReport:
    command: str
    passed: bool
    exit_code: int
    ending: str
    out_of_memory: bool
    output: str


@dataclass(frozen=True)
class Report:
    passed: bool
    commands: tuple[CommandReport, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def failure_text(self) -> str:
        return "\n\n".join(
            f"$ {c.command}\n(exit {c.exit_code}, {c.ending})\n{c.output}"
            for c in self.commands
            if not c.passed
        )


def _summarise(result: CommandResult) -> CommandReport:
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return CommandReport(
        command=result.command,
        passed=result.passed,
        exit_code=result.exit_code,
        ending=result.ending.value,
        out_of_memory=result.out_of_memory,
        output=redact(output)[-_OUTPUT_TAIL:],
    )


def merge_untracked(source: Path, destination: Path, tracked: frozenset[str]) -> None:
    """Copy what setup created into `destination`, never following a symlink.

    Existing entries win, and files tracked on the base commit are skipped so that a
    deletion in the candidate tree stays deleted.
    """

    def walk(src: Path, dst: Path, relative: str) -> None:
        with os.scandir(src) as entries:
            for entry in entries:
                name = f"{relative}{entry.name}"
                target = dst / entry.name
                if entry.is_dir(follow_symlinks=False):
                    if not os.path.lexists(target):
                        target.mkdir()
                    if target.is_dir() and not target.is_symlink():
                        walk(Path(entry.path), target, f"{name}/")
                elif name not in tracked and not os.path.lexists(target):
                    shutil.copy2(entry.path, target, follow_symlinks=False)

    walk(source, destination, "")


class Validator:
    def __init__(
        self,
        workspace: Workspace,
        config: RepositoryConfig,
        cancel: CancelToken | None = None,
    ) -> None:
        if not config.validation.commands or not config.validation.image:
            raise ValidationError("autopilot.yaml needs validation.image and validation.commands")
        self._workspace = workspace
        self._image = config.validation.image
        self._setup = config.validation.setup
        self._commands = config.validation.commands
        self._timeout = config.execution.timeout_minutes * 60
        self._cancel = cancel
        self._prepared = workspace.run_dir / "prepared"
        self._ready = workspace.run_dir / "prepared.ok"

    def prepare(self) -> None:
        """Install dependencies. Safe to call again; repeats only if it did not finish."""
        ensure_image(self._image)
        if self._ready.exists():
            return
        shutil.rmtree(self._prepared, ignore_errors=True)
        self._workspace.materialize(self._workspace.base_sha, self._prepared)
        if self._setup:
            results = run_in(
                self._image,
                self._prepared,
                self._setup,
                timeout_seconds=self._timeout,
                network=True,
                cancel=self._cancel,
            )
            if not all(result.passed for result in results):
                failure = Report(False, tuple(map(_summarise, results))).failure_text()
                raise ValidationError(f"dependency setup failed:\n{failure}")
        self._ready.touch()

    def validate(self, tree: str) -> Report:
        """Run the validation commands against exactly the files in `tree`."""
        self.prepare()
        with tempfile.TemporaryDirectory(prefix="autopilot-validate-") as scratch:
            candidate = Path(scratch) / "source"
            self._workspace.materialize(tree, candidate)
            merge_untracked(self._prepared, candidate, self._workspace.base_files())
            results = run_in(
                self._image,
                candidate,
                self._commands,
                timeout_seconds=self._timeout,
                cancel=self._cancel,
            )
        passed = len(results) == len(self._commands) and all(r.passed for r in results)
        return Report(passed=passed, commands=tuple(map(_summarise, results)))
