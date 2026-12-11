import subprocess
from pathlib import Path

import pytest
from autopilot_contracts.config import RepositoryConfig
from autopilot_engine.docker import find_docker, image_present
from autopilot_engine.validation import ValidationError, Validator, merge_untracked
from autopilot_engine.workspace import Workspace, WorkspaceManager

IMAGE = "python:3.13-slim"

needs_docker = pytest.mark.skipif(
    find_docker() is None or not image_present(IMAGE),
    reason=f"needs a running Docker with {IMAGE}",
)


def make_workspace(tmp_path: Path, files: dict[str, str]) -> Workspace:
    origin = tmp_path / "origin"
    origin.mkdir()
    for name, content in files.items():
        (origin / name).write_text(content)
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "base"]):
        subprocess.run(["git", *identity, *args], cwd=origin, check=True)
    return WorkspaceManager(tmp_path / "runs").create("r", str(origin), "main")


def config(commands: list[str], setup: list[str] | None = None) -> RepositoryConfig:
    return RepositoryConfig.model_validate(
        {
            "version": 1,
            "project": {"name": "p", "repository": "o/p"},
            "validation": {"image": IMAGE, "commands": commands, "setup": setup or []},
        }
    )


def test_commands_are_required(tmp_path: Path) -> None:
    workspace = make_workspace(tmp_path, {"a": "a"})
    with pytest.raises(ValidationError):
        Validator(workspace, config([]))


def test_merge_never_writes_through_a_symlink(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    source, destination = tmp_path / "source", tmp_path / "destination"
    (source / "dir").mkdir(parents=True)
    (source / "dir" / "planted").write_text("x")
    (source / "file").write_text("x")
    destination.mkdir()
    (destination / "dir").symlink_to(outside)
    (destination / "file").symlink_to(outside / "target")

    merge_untracked(source, destination, frozenset())

    assert list(outside.iterdir()) == []


@needs_docker
def test_setup_output_is_kept_and_candidate_changes_win(tmp_path: Path) -> None:
    workspace = make_workspace(tmp_path, {"value.txt": "base\n", "gone.txt": "x\n"})
    validator = Validator(
        workspace,
        config(
            commands=["cat value.txt deps/installed", "test ! -e gone.txt"],
            setup=["mkdir deps && cp value.txt deps/installed"],
        ),
    )
    (workspace.path / "value.txt").write_text("candidate\n")
    (workspace.path / "gone.txt").unlink()

    report = validator.validate(workspace.snapshot().tree)

    assert report.passed, report.failure_text()
    # The candidate's file, plus what setup produced from the base commit.
    assert report.commands[0].output.split() == ["candidate", "base"]


@needs_docker
def test_failing_command_is_reported(tmp_path: Path) -> None:
    workspace = make_workspace(tmp_path, {"a": "a"})
    report = Validator(workspace, config(["echo broken; exit 1"])).validate(
        workspace.snapshot().tree
    )
    assert not report.passed
    assert "broken" in report.failure_text()


@needs_docker
def test_failing_setup_is_not_a_verdict_on_the_code(tmp_path: Path) -> None:
    workspace = make_workspace(tmp_path, {"a": "a"})
    with pytest.raises(ValidationError, match="dependency setup failed"):
        Validator(workspace, config(["true"], setup=["exit 1"])).prepare()
