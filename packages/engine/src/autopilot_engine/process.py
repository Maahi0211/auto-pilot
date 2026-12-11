"""Safe subprocess execution for agent CLIs.

No shell, input on stdin, allowlisted environment, bounded output, and a timeout or
cancellation that takes down the whole process group.
"""

import contextlib
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import IO

ENV_ALLOWLIST = (
    "HOME",
    "PATH",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TERM",
    "TMPDIR",
    "CLAUDE_CONFIG_DIR",
    "CODEX_HOME",
)
MAX_OUTPUT_CHARS = 10_000_000
_POLL_SECONDS = 0.02


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()


class Ending(StrEnum):
    EXITED = "exited"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class ProcessResult:
    ending: Ending
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float
    truncated: bool = False


def scrubbed_env(source: Mapping[str, str] | None = None) -> dict[str, str]:
    """Only allowlisted variables, so tokens in the parent environment are not inherited."""
    source = os.environ if source is None else source
    return {key: source[key] for key in ENV_ALLOWLIST if key in source}


class _Collector(threading.Thread):
    def __init__(self, stream: IO[str], on_line: Callable[[str], None] | None) -> None:
        super().__init__(daemon=True)
        self._stream = stream
        self._on_line = on_line
        self._parts: list[str] = []
        self._size = 0
        self.truncated = False
        self.error: Exception | None = None

    def run(self) -> None:
        # Bounded reads, so one enormous line cannot exhaust memory.
        while line := self._stream.readline(MAX_OUTPUT_CHARS):
            if self._size + len(line) > MAX_OUTPUT_CHARS:
                self.truncated = True
            else:
                self._parts.append(line)
                self._size += len(line)
            if self._on_line and self.error is None:
                try:
                    self._on_line(line.rstrip("\n"))
                except Exception as exc:  # keep draining, report after the process ends
                    self.error = exc

    @property
    def text(self) -> str:
        return "".join(self._parts)


def _feed(stream: IO[str], data: str) -> None:
    with contextlib.suppress(BrokenPipeError, OSError):
        stream.write(data)
    with contextlib.suppress(BrokenPipeError, OSError):
        stream.close()


def _signal_group(pid: int, sig: signal.Signals) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, sig)


def run_process(
    argv: Sequence[str],
    *,
    cwd: Path,
    timeout_seconds: float,
    stdin: str = "",
    env: Mapping[str, str] | None = None,
    cancel: CancelToken | None = None,
    on_stdout_line: Callable[[str], None] | None = None,
    grace_seconds: float = 5.0,
) -> ProcessResult:
    """Run `argv` to completion, timeout or cancellation.

    Raises FileNotFoundError if the executable does not exist. A child that starts its
    own session can escape the group kill; OS-level isolation has to cover that.
    """
    started = time.monotonic()
    process = subprocess.Popen(
        list(argv),
        cwd=cwd,
        env=dict(scrubbed_env() if env is None else env),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    assert process.stdin and process.stdout and process.stderr
    out = _Collector(process.stdout, on_stdout_line)
    err = _Collector(process.stderr, None)
    out.start()
    err.start()
    threading.Thread(target=_feed, args=(process.stdin, stdin), daemon=True).start()

    ending = Ending.EXITED
    try:
        while process.poll() is None:
            if cancel is not None and cancel.cancelled:
                ending = Ending.CANCELLED
            elif time.monotonic() - started >= timeout_seconds:
                ending = Ending.TIMED_OUT
            else:
                time.sleep(_POLL_SECONDS)
                continue
            _signal_group(process.pid, signal.SIGTERM)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(grace_seconds)
            break
    finally:
        # Also removes stragglers left behind by a parent that has already exited.
        _signal_group(process.pid, signal.SIGKILL)
        process.wait()
        out.join(grace_seconds)
        err.join(grace_seconds)

    if out.error is not None:
        raise out.error
    return ProcessResult(
        ending=ending,
        returncode=process.returncode,
        stdout=out.text,
        stderr=err.text,
        duration_seconds=time.monotonic() - started,
        truncated=out.truncated or err.truncated,
    )
