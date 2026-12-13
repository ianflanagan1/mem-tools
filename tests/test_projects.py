import subprocess
from pathlib import Path

import pytest

from mem.projects import Locator, Place

# A git hook runs with variables that point git at the repository being committed, and fix the
# commit's author and date. Inside the hook they would reach the tests' own repositories.
_GIT_HOOK_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_PREFIX",
    "GIT_EDITOR",
    "GIT_AUTHOR_NAME",
    "GIT_AUTHOR_EMAIL",
    "GIT_AUTHOR_DATE",
    "GIT_COMMITTER_NAME",
    "GIT_COMMITTER_EMAIL",
    "GIT_COMMITTER_DATE",
)


def git(*args: str, cwd: Path) -> None:
    _ = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def unset_git_hook_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Leaves git none of the variables a git hook sets, so it works in the test's repositories."""
    for name in _GIT_HOOK_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repo at <root>/group/app, on branch main, with one commit."""
    unset_git_hook_variables(monkeypatch)
    path = tmp_path / "root" / "group" / "app"
    (path / "src").mkdir(parents=True)
    git("init", "--quiet", "--initial-branch", "main", cwd=path)
    git(
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "--quiet",
        "--allow-empty",
        "--message",
        "x",
        cwd=path,
    )
    return path


def test_a_directory_in_a_repo_is_placed_under_the_repo_and_its_branch(repo: Path):
    locator = Locator(repo.parents[1])
    assert locator.place(repo / "src") == Place("group/app", "main")


def test_worktrees_of_one_repo_are_placed_under_that_repo(repo: Path):
    worktree = repo.parents[1] / "app-feature"
    git("worktree", "add", "--quiet", "-b", "feature", str(worktree), cwd=repo)
    locator = Locator(repo.parents[1])
    assert locator.place(worktree) == Place("group/app", "feature (app-feature)")


def test_a_detached_worktree_is_named_as_detached(repo: Path):
    worktree = repo.parents[1] / "app-old"
    git("worktree", "add", "--quiet", "--detach", str(worktree), cwd=repo)
    assert Locator(repo.parents[1]).place(worktree) == Place("group/app", "detached (app-old)")


def test_a_folder_under_the_root_in_no_repo_is_its_own_project(tmp_path: Path):
    (tmp_path / "notes" / "deep").mkdir(parents=True)
    assert Locator(tmp_path).place(tmp_path / "notes" / "deep") == Place("notes")


def test_a_directory_outside_the_root_in_no_repo_has_no_place(tmp_path: Path):
    (tmp_path / "root").mkdir()
    (tmp_path / "elsewhere").mkdir()
    assert Locator(tmp_path / "root").place(tmp_path / "elsewhere") is None


def test_the_root_itself_has_no_place(tmp_path: Path):
    assert Locator(tmp_path).place(tmp_path) is None


def test_a_repo_outside_the_root_is_never_looked_at(repo: Path, tmp_path: Path):
    # Reading another app's folder, such as ~/Library/Containers/<app>, makes macOS ask the user.
    (tmp_path / "other-root").mkdir()
    assert Locator(tmp_path / "other-root").place(repo / "src") is None


def test_the_search_for_a_repo_stops_at_the_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    unset_git_hook_variables(monkeypatch)
    git("init", "--quiet", cwd=tmp_path)
    (tmp_path / "root" / "notes").mkdir(parents=True)
    assert Locator(tmp_path / "root").place(tmp_path / "root" / "notes") == Place("notes")
