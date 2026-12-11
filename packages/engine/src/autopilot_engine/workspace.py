"""Per-run workspaces.

Layout under the manager's root:

    <run_id>/repo.git     git metadata, outside anything the agent can reach
    <run_id>/workspace/   plain files, the only directory the agent works in

The workspace has no `.git`, so there is no configuration or hook in it to tamper with.
Validation and publishing use the *tree* returned by `snapshot`, never the live folder,
so what was validated is exactly what gets published.
"""

import posixpath
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from autopilot_engine.process import Ending, run_process, scrubbed_env

_RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_SYMLINK = "120000"
_GITLINK = "160000"


class WorkspaceError(RuntimeError):
    pass


@dataclass(frozen=True)
class Change:
    status: str  # A, M or D
    path: str


@dataclass(frozen=True)
class Snapshot:
    tree: str
    changes: tuple[Change, ...]
    diff: str
    unsafe_paths: tuple[str, ...]  # symlinks leaving the repository, nested repositories


def _git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    # Ignore the user's and system git configuration: aliases, filters, hooks, helpers.
    return (
        scrubbed_env()
        | {
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        }
        | (extra or {})
    )


def _git(args: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    result = run_process(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false", *args],
        cwd=cwd,
        env=_git_env(env),
        timeout_seconds=600,
    )
    if result.ending is not Ending.EXITED or result.returncode != 0:
        raise WorkspaceError(f"git failed: {result.stderr.strip()[:500]}")
    if result.truncated:
        raise WorkspaceError("git output was too large to process safely")
    return result.stdout


def _escapes(path: str, target: str) -> bool:
    if posixpath.isabs(target):
        return True
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
    return resolved == ".." or resolved.startswith("../")


class Workspace:
    def __init__(self, run_dir: Path, base_sha: str) -> None:
        self.run_dir = run_dir
        self.git_dir = run_dir / "repo.git"
        self.path = run_dir / "workspace"
        self.base_sha = base_sha

    def _repo(self, *args: str, env: dict[str, str] | None = None) -> str:
        prefix = [f"--git-dir={self.git_dir}", f"--work-tree={self.path}", "-c", "core.bare=false"]
        return _git([*prefix, *args], cwd=self.path, env=env)

    def read_base_file(self, path: str) -> str | None:
        """Read a file as it is on the base commit, e.g. `autopilot.yaml`."""
        if not self._repo("ls-tree", "--name-only", self.base_sha, "--", path).strip():
            return None
        return self._repo("cat-file", "blob", f"{self.base_sha}:{path}")

    def base_files(self) -> frozenset[str]:
        listing = self._repo("ls-tree", "-r", "-z", "--name-only", self.base_sha)
        return frozenset(filter(None, listing.split("\0")))

    def reset(self, tree: str) -> None:
        """Put the workspace back to exactly `tree`, discarding anything else."""
        shutil.rmtree(self.path, ignore_errors=True)
        self.path.mkdir()
        self._repo("read-tree", tree)
        self._repo("checkout-index", "--all", "--force")

    def snapshot(self) -> Snapshot:
        """Record the workspace as a git tree. Ignored files are left out of it."""
        self._repo("add", "--all")
        tree = self._repo("write-tree").strip()
        compare = ["--cached", "--no-renames", "--no-ext-diff", "--no-textconv", self.base_sha]

        fields = self._repo("diff", *compare, "--raw", "-z").split("\0")
        changes: list[Change] = []
        unsafe: list[str] = []
        # Raw format alternates ":oldmode newmode oldsha newsha status" and the path.
        for meta, path in zip(fields[::2], fields[1::2], strict=False):
            _, new_mode, _, new_sha, status = meta.split()
            changes.append(Change(status=status, path=path))
            if new_mode == _GITLINK or (
                new_mode == _SYMLINK and _escapes(path, self._repo("cat-file", "blob", new_sha))
            ):
                unsafe.append(path)

        return Snapshot(
            tree=tree,
            changes=tuple(changes),
            diff=self._repo("diff", *compare, "--binary"),
            unsafe_paths=tuple(unsafe),
        )

    def commit(self, tree: str, message: str, identity: dict[str, str]) -> str:
        """Create a commit of `tree` on top of the base commit. No branch is moved."""
        return self._repo("commit-tree", tree, "-p", self.base_sha, "-m", message,
                          env=identity).strip()  # fmt: skip

    def remote_branch(self, url: str, branch: str, env: dict[str, str]) -> str | None:
        output = self._repo("ls-remote", "--", url, f"refs/heads/{branch}", env=env)
        return output.split()[0] if output.strip() else None

    def push(self, url: str, commit: str, branch: str, env: dict[str, str]) -> None:
        """Create `branch` on the remote. Never forces."""
        self._repo("push", "--", url, f"{commit}:refs/heads/{branch}", env=env)

    def materialize(self, tree: str, destination: Path) -> None:
        """Write exactly the contents of `tree` into an empty `destination`."""
        destination.mkdir(parents=True, exist_ok=True)
        if any(destination.iterdir()):
            raise WorkspaceError("destination is not empty")
        with tempfile.TemporaryDirectory() as scratch:
            env = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
            self._repo("read-tree", tree, env=env)
            self._repo("checkout-index", "--all", f"--prefix={destination}/", env=env)


class WorkspaceManager:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _run_dir(self, run_id: str) -> Path:
        if not _RUN_ID.fullmatch(run_id):
            raise WorkspaceError(f"invalid run id: {run_id!r}")
        return self.root / run_id

    def create(
        self,
        run_id: str,
        source: str,
        base_ref: str = "HEAD",
        env: dict[str, str] | None = None,
    ) -> Workspace:
        """Clone `source` and check out `base_ref` into a fresh workspace."""
        run_dir = self._run_dir(run_id)
        if base_ref.startswith("-"):
            raise WorkspaceError(f"invalid ref: {base_ref!r}")
        if run_dir.exists():
            raise WorkspaceError(f"workspace for {run_id} already exists")
        (run_dir / "workspace").mkdir(parents=True)
        try:
            git_dir = run_dir / "repo.git"
            _git(
                ["clone", "--bare", "--no-hardlinks", "--", source, str(git_dir)],
                cwd=run_dir,
                env=env,
            )
            base_sha = _git(
                [f"--git-dir={git_dir}", "rev-parse", "--verify", f"{base_ref}^{{commit}}"],
                cwd=run_dir,
            ).strip()
            workspace = Workspace(run_dir, base_sha)
            workspace.reset(base_sha)
        except BaseException:
            shutil.rmtree(run_dir, ignore_errors=True)
            raise
        return workspace

    def open(self, run_id: str, base_sha: str) -> Workspace:
        """Reattach to a workspace after a restart."""
        workspace = Workspace(self._run_dir(run_id), base_sha)
        if not (workspace.git_dir.is_dir() and workspace.path.is_dir()):
            raise WorkspaceError(f"workspace for {run_id} is missing")
        return workspace

    def remove(self, run_id: str) -> None:
        # rmtree does not follow symlinks, so links made by an agent are only unlinked.
        shutil.rmtree(self._run_dir(run_id), ignore_errors=True)
