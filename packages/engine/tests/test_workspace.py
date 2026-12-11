import subprocess
from pathlib import Path

import pytest
from autopilot_engine.workspace import Change, Workspace, WorkspaceError, WorkspaceManager


def git(cwd: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    return subprocess.run(
        ["git", *identity, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def origin(tmp_path: Path) -> Path:
    repo = tmp_path / "origin"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "app.py").write_text("print(1)\n")
    (repo / "old.txt").write_text("old\n")
    (repo / ".gitignore").write_text("build/\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo


@pytest.fixture
def manager(tmp_path: Path) -> WorkspaceManager:
    return WorkspaceManager(tmp_path / "runs")


@pytest.fixture
def workspace(manager: WorkspaceManager, origin: Path) -> Workspace:
    return manager.create("run-1", str(origin), "main")


def test_workspace_holds_files_but_no_git_metadata(workspace: Workspace) -> None:
    assert (workspace.path / "app.py").read_text() == "print(1)\n"
    assert not (workspace.path / ".git").exists()


def test_snapshot_lists_changes_and_leaves_origin_alone(workspace: Workspace, origin: Path) -> None:
    (workspace.path / "app.py").write_text("print(2)\n")
    (workspace.path / "old.txt").unlink()
    (workspace.path / "new.py").write_text("x = 1\n")
    (workspace.path / "build").mkdir()
    (workspace.path / "build" / "out.bin").write_text("ignored")

    snapshot = workspace.snapshot()

    assert set(snapshot.changes) == {
        Change("M", "app.py"),
        Change("D", "old.txt"),
        Change("A", "new.py"),
    }
    assert "+print(2)" in snapshot.diff
    assert snapshot.unsafe_paths == ()
    assert (origin / "app.py").read_text() == "print(1)\n"
    assert git(origin, "status", "--porcelain") == ""


def test_materialized_tree_is_exactly_what_was_recorded(
    workspace: Workspace, tmp_path: Path
) -> None:
    (workspace.path / "new.py").write_text("recorded\n")
    (workspace.path / "build").mkdir()
    (workspace.path / "build" / "helper.py").write_text("ignored, so never validated")
    snapshot = workspace.snapshot()
    (workspace.path / "new.py").write_text("changed afterwards\n")

    workspace.materialize(snapshot.tree, tmp_path / "out")

    assert (tmp_path / "out" / "new.py").read_text() == "recorded\n"
    assert not (tmp_path / "out" / "build").exists()
    assert workspace.snapshot().tree != snapshot.tree


def test_hooks_and_config_planted_by_the_agent_do_nothing(
    workspace: Workspace, tmp_path: Path
) -> None:
    marker = tmp_path / "ran"
    planted = workspace.path / ".git"
    (planted / "hooks").mkdir(parents=True)
    (planted / "config").write_text(f"[core]\n\tfsmonitor = touch {marker}\n")
    (planted / "hooks" / "post-index-change").write_text(f"#!/bin/sh\ntouch {marker}\n")
    (planted / "hooks" / "post-index-change").chmod(0o755)
    (workspace.path / ".gitattributes").write_text("*.py filter=evil diff=evil\n")
    (workspace.path / "app.py").write_text("print(3)\n")

    snapshot = workspace.snapshot()

    assert not marker.exists()
    assert not any(change.path.startswith(".git/") for change in snapshot.changes)


def test_symlinks_leaving_the_repository_are_reported(workspace: Workspace) -> None:
    (workspace.path / "sub").mkdir()
    (workspace.path / "sub" / "fine").symlink_to("../app.py")
    (workspace.path / "sub" / "up").symlink_to("../../secret")
    (workspace.path / "absolute").symlink_to("/etc/hosts")

    snapshot = workspace.snapshot()

    assert set(snapshot.unsafe_paths) == {"sub/up", "absolute"}


def test_nested_repository_is_reported(workspace: Workspace) -> None:
    nested = workspace.path / "vendor"
    nested.mkdir()
    git(nested, "init", "-q")
    (nested / "hidden.py").write_text("x")
    git(nested, "add", "-A")
    git(nested, "commit", "-q", "-m", "n")

    assert workspace.snapshot().unsafe_paths == ("vendor",)


def test_base_file_ignores_workspace_edits(workspace: Workspace) -> None:
    (workspace.path / "app.py").write_text("tampered\n")
    assert workspace.read_base_file("app.py") == "print(1)\n"
    assert workspace.read_base_file("autopilot.yaml") is None


@pytest.mark.parametrize("run_id", ["", "..", "../x", "a/b", "-x", "x" * 65])
def test_run_id_cannot_leave_the_root(manager: WorkspaceManager, run_id: str) -> None:
    with pytest.raises(WorkspaceError):
        manager.remove(run_id)


def test_ref_cannot_be_an_option(manager: WorkspaceManager, origin: Path) -> None:
    with pytest.raises(WorkspaceError):
        manager.create("r", str(origin), "--upload-pack=x")


def test_failed_create_leaves_nothing(manager: WorkspaceManager, origin: Path) -> None:
    with pytest.raises(WorkspaceError):
        manager.create("r", str(origin), "no-such-branch")
    assert not (manager.root / "r").exists()


def test_reopen_and_remove_without_following_links(
    manager: WorkspaceManager, workspace: Workspace, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep").write_text("k")
    (workspace.path / "link").symlink_to(outside)

    reopened = manager.open("run-1", workspace.base_sha)
    assert reopened.snapshot().tree == workspace.snapshot().tree
    manager.remove("run-1")

    assert not workspace.run_dir.exists()
    assert (outside / "keep").exists()
    with pytest.raises(WorkspaceError):
        manager.open("run-1", workspace.base_sha)


def test_existing_workspace_is_not_overwritten(
    manager: WorkspaceManager, workspace: Workspace, origin: Path
) -> None:
    with pytest.raises(WorkspaceError):
        manager.create("run-1", str(origin))
