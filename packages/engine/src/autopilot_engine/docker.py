"""Locate and call the Docker client."""

import os
import shutil
from pathlib import Path

from autopilot_engine.process import Ending, ProcessResult, run_process, scrubbed_env

# Docker Desktop installs its client here, which is not always on PATH.
_FALLBACKS = (
    Path.home() / ".docker" / "bin" / "docker",
    Path("/Applications/Docker.app/Contents/Resources/bin/docker"),
)


class DockerError(RuntimeError):
    pass


def find_docker() -> str | None:
    found = shutil.which("docker")
    if found:
        return found
    return next((str(path) for path in _FALLBACKS if path.is_file()), None)


def docker_env(executable: str) -> dict[str, str]:
    env = scrubbed_env()
    for key in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG"):
        if key in os.environ:
            env[key] = os.environ[key]
    # Credential helpers live next to the client and are looked up on PATH.
    env["PATH"] = os.pathsep.join([str(Path(executable).parent), env.get("PATH", "")])
    return env


def docker(*args: str, timeout_seconds: float = 60.0) -> ProcessResult:
    executable = find_docker()
    if executable is None:
        raise DockerError("the docker client was not found")
    result = run_process(
        [executable, *args],
        cwd=Path.home(),
        env=docker_env(executable),
        timeout_seconds=timeout_seconds,
    )
    if result.ending is not Ending.EXITED:
        raise DockerError(f"docker {args[0]} did not finish: {result.ending.value}")
    return result


def image_present(image: str) -> bool:
    try:
        return docker("image", "inspect", "--format", "{{.Id}}", image).returncode == 0
    except DockerError:
        return False


def ensure_image(image: str, timeout_seconds: float = 600.0) -> None:
    """Pull `image` if it is not already local. This is the only step that needs a registry."""
    if image_present(image):
        return
    result = docker("pull", "--quiet", image, timeout_seconds=timeout_seconds)
    if result.returncode != 0:
        raise DockerError(f"could not pull {image}: {result.stderr.strip()[:500]}")
