from pathlib import Path

import pytest
from autopilot_engine.events import EventLog
from autopilot_engine.policies import Verdict, evaluate, matches
from autopilot_engine.redaction import MASK, redact
from autopilot_engine.workspace import Change, Snapshot

# Built at run time so that no secret-shaped text is stored in the repository.
GITHUB = "ghp_" + "a1" * 18
ANTHROPIC = "sk-ant-" + "x" * 30
KEY = "-----BEGIN " + "PRIVATE KEY-----\nabc\n-----END " + "PRIVATE KEY-----"


def snapshot(*changes: Change, diff: str = "", unsafe: tuple[str, ...] = ()) -> Snapshot:
    return Snapshot(tree="t", changes=changes, diff=diff, unsafe_paths=unsafe)


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/ci.yml",
        ".GitHub/x",
        ".github",
        "package.json",
        "web/package.json",
        "autopilot.yaml",
        "sub/CLAUDE.md",
        "db/migrations/001.sql",
        "tests/conftest.py",
    ],
)
def test_default_protected_paths_need_approval(path: str) -> None:
    assert evaluate(snapshot(Change("M", path))).verdict is Verdict.NEEDS_APPROVAL


def test_ordinary_change_is_allowed() -> None:
    assert evaluate(snapshot(Change("M", "src/app.py"))).verdict is Verdict.ALLOW


def test_repository_paths_add_to_the_defaults() -> None:
    change = Change("M", "src/auth/login.py")
    assert evaluate(snapshot(change), ["src/auth/**"]).verdict is Verdict.NEEDS_APPROVAL
    assert not matches("src/authors.py", "src/auth/**")


def test_deleting_a_test_needs_approval() -> None:
    assert evaluate(snapshot(Change("D", "tests/test_a.py"))).verdict is Verdict.NEEDS_APPROVAL
    assert evaluate(snapshot(Change("M", "tests/test_a.py"))).verdict is Verdict.ALLOW


@pytest.mark.parametrize("secret", [GITHUB, ANTHROPIC, KEY.splitlines()[0]])
def test_added_secret_is_forbidden(secret: str) -> None:
    result = evaluate(snapshot(Change("M", "a.py"), diff=f"+++ b/a.py\n+x = '{secret}'\n"))
    assert result.verdict is Verdict.FORBIDDEN
    assert secret not in " ".join(result.reasons)


def test_removing_a_secret_is_allowed() -> None:
    result = evaluate(snapshot(Change("M", "a.py"), diff=f"-x = '{GITHUB}'\n+x = None\n"))
    assert result.verdict is Verdict.ALLOW


def test_unsafe_paths_are_forbidden() -> None:
    assert evaluate(snapshot(unsafe=("link",))).verdict is Verdict.FORBIDDEN


@pytest.mark.parametrize(
    "text",
    [
        GITHUB,
        ANTHROPIC,
        KEY,
        'API_KEY="hunter2hunter2"',
        "password: hunter2hunter2",
        "postgres://user:hunter2hunter2@localhost/db",
    ],
)
def test_redaction(text: str) -> None:
    cleaned = redact(f"before {text} after")
    assert MASK in cleaned
    for secret in ("hunter2", GITHUB, ANTHROPIC, "abc\n"):
        assert secret not in cleaned


def test_redaction_leaves_ordinary_text() -> None:
    text = "def token_count(text): return len(text.split())"
    assert redact(text) == text


def test_event_log_redacts_numbers_and_survives_a_crash(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    log = EventLog("r", path)
    log.emit("a", {"nested": [{"value": GITHUB}]})
    log.emit("b")
    with path.open("a") as handle:
        handle.write('{"run_id": "r", "seq": 3, "ty')  # a write cut short

    reopened = EventLog("r", path)
    reopened.emit("c")

    assert [(e.seq, e.type) for e in reopened.read()] == [(1, "a"), (2, "b"), (3, "c")]
    assert GITHUB not in path.read_text()
