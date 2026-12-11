"""Run repository commands in a locked-down container (ARCHITECTURE.md section 19).

The code under test is untrusted. It gets a copy of the source, no network, no host
environment, no `.git`, and bounded CPU, memory and processes.
"""

import os
import shutil
import tempfile
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from autopilot_contracts.config import IMAGE_PATTERN

from autopilot_engine.docker import DockerError, docker, docker_env, find_docker, image_present
from autopilot_engine.process import CancelToken, Ending, run_process

WORKDIR = "/workspace"
# Distinct from the Compose project, whose containers also start with "autopilot-".
CONTAINER_PREFIX = "autopilot-validate-"


@dataclass(frozen=True)
class Limits:
    memory: str = "2g"
    cpus: float = 2.0
    pids: int = 512
    tmp_size: str = "512m"


@dataclass(frozen=True)
class CommandResult:
    command: str
    ending: Ending
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float
    out_of_memory: bool = False

    @property
    def passed(self) -> bool:
        return self.ending is Ending.EXITED and self.exit_code == 0 and not self.out_of_memory


def container_args(
    image: str,
    name: str,
    source: Path,
    command: str,
    limits: Limits,
    network: bool = False,
) -> list[str]:
    if not IMAGE_PATTERN.fullmatch(image):
        # Also stops an image name such as `--privileged` being read as an option.
        raise ValueError(f"invalid image name: {image!r}")
    return [
        "run",
        "--name", name,
        "--pull", "never",
        "--network", "bridge" if network else "none",
        "--read-only",
        "--tmpfs", f"/tmp:rw,exec,size={limits.tmp_size}",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--memory", limits.memory,
        "--memory-swap", limits.memory,
        "--cpus", str(limits.cpus),
        "--pids-limit", str(limits.pids),
        "--env", "HOME=/tmp",
        "--env", "CI=1",
        "--mount", f"type=bind,source={source},target={WORKDIR}",
        "--workdir", WORKDIR,
        "--entrypoint", "sh",
        image,
        "-c", command,
    ]  # fmt: skip


def _run_one(
    image: str,
    source: Path,
    command: str,
    limits: Limits,
    timeout_seconds: float,
    cancel: CancelToken | None,
    network: bool,
) -> CommandResult:
    executable = find_docker()
    if executable is None:
        raise DockerError("the docker client was not found")
    name = f"{CONTAINER_PREFIX}{uuid.uuid4().hex[:16]}"
    try:
        result = run_process(
            [executable, *container_args(image, name, source, command, limits, network)],
            cwd=source,
            env=docker_env(executable),
            timeout_seconds=timeout_seconds,
            cancel=cancel,
        )
        state = docker("inspect", "--format", "{{.State.OOMKilled}}", name)
        if result.ending is Ending.EXITED and state.returncode != 0:
            # No container was created, so this says nothing about the code under test.
            raise DockerError(f"could not start the container: {result.stderr.strip()[:500]}")
        return CommandResult(
            command=command,
            ending=result.ending,
            exit_code=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
            duration_seconds=result.duration_seconds,
            out_of_memory=state.stdout.strip() == "true",
        )
    finally:
        # Killing the client does not stop the container, so always remove it.
        docker("rm", "--force", name)


def run_in(
    image: str,
    directory: Path,
    commands: Sequence[str],
    *,
    timeout_seconds: float,
    limits: Limits | None = None,
    cancel: CancelToken | None = None,
    network: bool = False,
) -> list[CommandResult]:
    """Run commands in order with `directory` mounted writable, stopping at a failure.

    The container can change `directory`, so pass a disposable one. `commands` must come
    from the base branch configuration, never from agent output. The timeout applies to
    each command.
    """
    if not image_present(image):
        raise DockerError(f"image {image} is not available locally")
    results: list[CommandResult] = []
    for command in commands:
        result = _run_one(
            image, directory, command, limits or Limits(), timeout_seconds, cancel, network
        )
        results.append(result)
        if not result.passed:
            break
    return results


def run_commands(
    image: str,
    source: Path,
    commands: Sequence[str],
    *,
    timeout_seconds: float,
    limits: Limits | None = None,
    cancel: CancelToken | None = None,
) -> list[CommandResult]:
    """Like `run_in`, but on a throwaway copy of `source` without its `.git`."""
    scratch = Path(tempfile.mkdtemp(prefix="autopilot-validate-"))
    try:
        copy = scratch / "source"
        shutil.copytree(source, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        return run_in(
            image, copy, commands, timeout_seconds=timeout_seconds, limits=limits, cancel=cancel
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
