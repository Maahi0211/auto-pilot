import os
import sys
import threading
import time
from pathlib import Path

import pytest
from autopilot_engine.process import CancelToken, Ending, run_process, scrubbed_env


def python(code: str, *args: str) -> list[str]:
    return [sys.executable, "-c", code, *args]


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_until_dead(pid: int) -> bool:
    deadline = time.monotonic() + 5
    while alive(pid) and time.monotonic() < deadline:
        time.sleep(0.02)
    return not alive(pid)


def test_stdin_is_delivered_and_lines_are_streamed(tmp_path: Path) -> None:
    lines: list[str] = []
    result = run_process(
        python("import sys; print(sys.stdin.read().upper())"),
        cwd=tmp_path,
        stdin="a\nb",
        timeout_seconds=10,
        on_stdout_line=lines.append,
    )
    assert (result.ending, result.returncode) == (Ending.EXITED, 0)
    assert lines == ["A", "B"]


def test_arguments_are_not_interpreted_by_a_shell(tmp_path: Path) -> None:
    hostile = "$(touch pwned); `touch pwned` && touch pwned"
    result = run_process(
        python("import sys; print(sys.argv[1])", hostile), cwd=tmp_path, timeout_seconds=10
    )
    assert result.stdout.strip() == hostile
    assert not (tmp_path / "pwned").exists()


def test_environment_is_allowlisted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    result = run_process(
        python("import os; print(sorted(os.environ))"), cwd=tmp_path, timeout_seconds=10
    )
    assert "GITHUB_TOKEN" not in result.stdout
    assert "ANTHROPIC_API_KEY" not in result.stdout
    assert scrubbed_env({"PATH": "p", "SECRET": "s"}) == {"PATH": "p"}


# Starts a grandchild that ignores SIGTERM, prints its pid, then waits.
SPAWN_STUBBORN_CHILD = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c",
    "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    "print('ready', flush=True); time.sleep(60)"], stdout=subprocess.PIPE, text=True)
child.stdout.readline()
print(child.pid, flush=True)
time.sleep(float(sys.argv[1]))
"""


def test_timeout_kills_the_whole_group(tmp_path: Path) -> None:
    result = run_process(
        python(SPAWN_STUBBORN_CHILD, "60"), cwd=tmp_path, timeout_seconds=2, grace_seconds=0.5
    )
    assert result.ending is Ending.TIMED_OUT
    assert wait_until_dead(int(result.stdout.split()[0]))


def test_cancel_kills_the_whole_group(tmp_path: Path) -> None:
    cancel = CancelToken()
    pids: list[int] = []

    def on_line(line: str) -> None:
        pids.append(int(line))
        threading.Timer(0.1, cancel.cancel).start()

    result = run_process(
        python(SPAWN_STUBBORN_CHILD, "60"),
        cwd=tmp_path,
        timeout_seconds=30,
        cancel=cancel,
        on_stdout_line=on_line,
        grace_seconds=0.5,
    )
    assert result.ending is Ending.CANCELLED
    assert result.duration_seconds < 10
    assert wait_until_dead(pids[0])


def test_stragglers_are_removed_after_a_normal_exit(tmp_path: Path) -> None:
    result = run_process(
        python(SPAWN_STUBBORN_CHILD, "0"), cwd=tmp_path, timeout_seconds=30, grace_seconds=1
    )
    assert result.ending is Ending.EXITED
    assert wait_until_dead(int(result.stdout.split()[0]))


def test_output_is_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("autopilot_engine.process.MAX_OUTPUT_CHARS", 100)
    result = run_process(python("print('x' * 10_000)"), cwd=tmp_path, timeout_seconds=10)
    assert result.truncated
    assert len(result.stdout) <= 100


def test_failing_line_callback_is_reported(tmp_path: Path) -> None:
    def boom(_: str) -> None:
        raise RuntimeError("sink failed")

    with pytest.raises(RuntimeError, match="sink failed"):
        run_process(python("print(1)"), cwd=tmp_path, timeout_seconds=10, on_stdout_line=boom)


def test_missing_executable_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        run_process(["definitely-not-a-real-binary"], cwd=tmp_path, timeout_seconds=1)
