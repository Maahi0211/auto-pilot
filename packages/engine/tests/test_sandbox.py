"""Isolation checks against real containers. Skipped when Docker or the image is absent."""

import re
import threading
from pathlib import Path

import pytest
from autopilot_engine.docker import DockerError, docker, find_docker, image_present
from autopilot_engine.process import CancelToken, Ending
from autopilot_engine.sandbox import (
    CONTAINER_PREFIX,
    CommandResult,
    Limits,
    container_args,
    run_commands,
)

IMAGE = "python:3.13-slim"

needs_docker = pytest.mark.skipif(
    find_docker() is None or not image_present(IMAGE),
    reason=f"needs a running Docker with {IMAGE}",
)


def run(source: Path, command: str, **kwargs: object) -> CommandResult:
    kwargs.setdefault("timeout_seconds", 60)
    return run_commands(IMAGE, source, [command], **kwargs)[0]  # type: ignore[arg-type]


def leftovers() -> str:
    return docker(
        "ps", "--all", "--filter", f"name={CONTAINER_PREFIX}", "--format", "{{.Names}}"
    ).stdout


@pytest.mark.parametrize("image", ["--privileged", "-v", "a b", "", "x;rm"])
def test_image_name_cannot_inject_options(image: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        container_args(image, "n", tmp_path, "true", Limits())


@needs_docker
def test_passing_and_failing_commands(tmp_path: Path) -> None:
    (tmp_path / "hello.py").write_text("print('hi')\n")
    results = run_commands(
        IMAGE,
        tmp_path,
        ["python hello.py", "exit 3", "echo never"],
        timeout_seconds=60,
    )
    assert [(r.exit_code, r.passed) for r in results] == [(0, True), (3, False)]
    assert results[0].stdout.strip() == "hi"
    assert leftovers() == ""


@needs_docker
def test_no_network(tmp_path: Path) -> None:
    code = "import socket; socket.create_connection(('1.1.1.1', 443), timeout=5)"
    result = run(tmp_path, f'python -c "{code}"')
    assert not result.passed
    assert "Network is unreachable" in result.stderr


@needs_docker
def test_no_host_environment_home_or_docker_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "canary-secret")
    result = run(tmp_path, f"env; ls {Path.home()} /var/run/docker.sock 2>&1; true")
    assert "canary-secret" not in result.stdout
    assert result.stdout.count("No such file or directory") == 2


@needs_docker
def test_filesystem_and_privileges_are_restricted(tmp_path: Path) -> None:
    result = run(
        tmp_path, "touch /etc/x 2>&1; id -u; grep -E 'CapEff|NoNewPrivs' /proc/self/status"
    )
    assert "Read-only file system" in result.stdout
    assert re.search(r"CapEff:\s+0{16}", result.stdout)
    assert re.search(r"NoNewPrivs:\s+1", result.stdout)
    assert "\n0\n" not in result.stdout


@needs_docker
def test_changes_do_not_reach_the_source_and_git_is_hidden(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / "keep.txt").write_text("original")
    result = run(tmp_path, "ls -a; echo changed > keep.txt; touch created")
    assert result.passed
    assert ".git" not in result.stdout.split()
    assert (tmp_path / "keep.txt").read_text() == "original"
    assert not (tmp_path / "created").exists()


@needs_docker
def test_memory_limit(tmp_path: Path) -> None:
    result = run(tmp_path, "python -c 'x = bytearray(400_000_000)'", limits=Limits(memory="64m"))
    assert not result.passed
    assert result.out_of_memory


@needs_docker
def test_process_limit(tmp_path: Path) -> None:
    code = (
        "import subprocess\n"
        "p = []\n"
        "for _ in range(200): p.append(subprocess.Popen(['sleep', '5']))\n"
    )
    (tmp_path / "fork.py").write_text(code)
    result = run(tmp_path, "python fork.py", limits=Limits(pids=32))
    assert not result.passed
    assert "Resource temporarily unavailable" in result.stderr


@needs_docker
def test_cpu_limit_is_applied(tmp_path: Path) -> None:
    result = run(tmp_path, "cat /sys/fs/cgroup/cpu.max", limits=Limits(cpus=1.0))
    quota, period = result.stdout.split()
    assert quota == period


@needs_docker
def test_timeout_removes_the_container(tmp_path: Path) -> None:
    result = run(tmp_path, "sleep 60", timeout_seconds=3)
    assert result.ending is Ending.TIMED_OUT
    assert not result.passed
    assert leftovers() == ""


@needs_docker
def test_cancel_removes_the_container(tmp_path: Path) -> None:
    cancel = CancelToken()
    threading.Timer(2, cancel.cancel).start()
    result = run(tmp_path, "sleep 60", cancel=cancel)
    assert result.ending is Ending.CANCELLED
    assert leftovers() == ""


@needs_docker
def test_docker_failure_is_not_reported_as_a_failed_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Skip the early image check so that `docker run` itself is what fails.
    monkeypatch.setattr("autopilot_engine.sandbox.image_present", lambda _: True)
    with pytest.raises(DockerError, match="could not start"):
        run_commands("autopilot-no-such-image:none", tmp_path, ["true"], timeout_seconds=60)
