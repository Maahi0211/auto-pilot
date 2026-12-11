"""Shared options, output, errors and exit codes (ARCHITECTURE.md section 12)."""

import functools
import json
import sys
from collections.abc import Callable
from typing import Annotated, Any

import typer
from autopilot_client import (
    DEFAULT_API_URL,
    ApiClient,
    ApiError,
    Unreachable,
    load_json,
)
from rich.console import Console
from rich.markup import escape
from rich.table import Table

EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_AUTH = 3
EXIT_NOT_FOUND = 4
EXIT_CONFLICT = 5
EXIT_WAITING = 6
EXIT_UNAVAILABLE = 7

_BY_STATUS = {
    401: EXIT_AUTH,
    403: EXIT_AUTH,
    429: EXIT_AUTH,
    404: EXIT_NOT_FOUND,
    409: EXIT_CONFLICT,
    422: EXIT_USAGE,
    502: EXIT_UNAVAILABLE,
}

console = Console()
errors = Console(stderr=True)

Json = Annotated[bool, typer.Option("--json", help="Machine-readable output.")]
NoInput = Annotated[bool, typer.Option("--no-input", help="Never prompt.")]


def fail(message: str, code: int = EXIT_FAILED) -> typer.Exit:
    errors.print(f"[red]error:[/] {escape(message)}")
    return typer.Exit(code)


def handled[**P, R](command: Callable[P, R]) -> Callable[P, R]:
    """Turn API failures into a message and the matching exit code."""

    @functools.wraps(command)
    def run(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return command(*args, **kwargs)
        except ApiError as exc:
            hint = " (run `ap login`)" if exc.status == 401 else ""
            raise fail(f"{exc}{hint}", _BY_STATUS.get(exc.status, EXIT_FAILED)) from exc
        except Unreachable as exc:
            raise fail(f"{exc}\nStart it with scripts/start.sh", EXIT_UNAVAILABLE) from exc

    return run


def api_url() -> str:
    return str(load_json("cli.json").get("api_url") or DEFAULT_API_URL)


def client() -> ApiClient:
    return ApiClient(api_url(), load_json("cli.json").get("token"))


def emit(data: Any) -> None:
    typer.echo(json.dumps(data))


def table(columns: list[str], rows: list[list[Any]], empty: str) -> None:
    if not rows:
        console.print(empty)
        return
    result = Table(*columns)
    for row in rows:
        # Titles and names come from Jira and GitHub: never read them as markup.
        result.add_row(*(clean(str(value)) if value else "-" for value in row))
    console.print(result)


def clean(text: str) -> str:
    """Make untrusted text safe to print: no markup, no terminal escape sequences."""
    printable = "".join(c for c in text if c.isprintable() or c in "\n\t")
    return escape(printable)


def interactive(no_input: bool) -> bool:
    return not no_input and sys.stdin.isatty()
