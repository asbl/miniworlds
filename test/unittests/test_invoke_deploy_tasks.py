from shutil import which
from subprocess import run
from types import SimpleNamespace

import pytest
from invoke import Config, Context
from invoke.exceptions import UnexpectedExit

import tasks


pytestmark = pytest.mark.unit


class DummyContext:
    pass


def _patch_branches(monkeypatch):
    def current_branch(c, repo_path, name):
        return "main" if name == "Main" else "physics-main"

    monkeypatch.setattr(tasks, "_current_branch", current_branch)
    monkeypatch.setattr(tasks, "_push_branch", lambda *args, **kwargs: None)


@pytest.mark.skipif(which("git") is None, reason="requires Git for temporary repositories")
def test_branch_preflight_allows_local_commits_and_checks_live_origin(tmp_path):
    def git(path, *args):
        return run(
            ["git", "-C", str(path), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    remote = tmp_path / "origin.git"
    local = tmp_path / "local checkout"
    other = tmp_path / "other"
    git(tmp_path, "init", "--bare", "--initial-branch=main", str(remote))
    git(tmp_path, "clone", str(remote), str(local))
    git(local, "commit", "--allow-empty", "-m", "Local commit")
    git(local, "tag", "-a", "v1.0", "-m", "Unpublished tag")
    git(local, "config", "push.followTags", "true")
    context = Context(config=Config(overrides={"run": {"in_stream": False}}))

    tasks._push_branch(context, str(local), "main", dry_run=True)
    assert git(remote, "for-each-ref") == ""
    tasks._push_branch(context, str(local), "main")
    assert git(remote, "rev-parse", "main") == git(local, "rev-parse", "HEAD")
    assert git(remote, "tag") == ""

    git(tmp_path, "clone", str(remote), str(other))
    git(other, "commit", "--allow-empty", "-m", "Remote commit")
    git(other, "push", "origin", "main")
    git(local, "commit", "--allow-empty", "-m", "Another local commit")
    assert git(local, "rev-parse", "origin/main") != git(remote, "rev-parse", "main")

    with pytest.raises(UnexpectedExit) as failure:
        tasks._push_branch(context, str(local), "main", dry_run=True)
    assert "fetch first" in failure.value.result.stdout + failure.value.result.stderr


def test_deploy_push_checks_remote_sync_before_pushing(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(
        tasks,
        "_push_branch",
        lambda c, repo_path, branch, *, dry_run=False: events.append((repo_path, branch, dry_run)),
    )
    monkeypatch.setattr(tasks, "tests_run", lambda c: None)
    monkeypatch.setattr(tasks, "docs_l10n_check", lambda c: None)
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append("push"),
    )

    tasks.deploy_push.body(DummyContext())

    assert events[:2] == [(tasks.REPO_ROOT, "main", True), (tasks.PHYSICS_REPO, "physics-main", True)]
    assert events[-1] == "push"


def test_deploy_push_runs_tests_before_pushing(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "tests_run", lambda c: events.append("tests"))
    monkeypatch.setattr(tasks, "docs_l10n_check", lambda c: events.append("l10n"))
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append(
            ("push", main_branch, physics_branch, tags)
        ),
    )

    tasks.deploy_push.body(DummyContext(), tags=True)

    assert events == ["tests", "l10n", ("push", "main", "physics-main", True)]


def test_deploy_push_can_skip_tests_explicitly(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "tests_run", lambda c: events.append("tests"))
    monkeypatch.setattr(tasks, "docs_l10n_check", lambda c: events.append("l10n"))
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append("push"),
    )

    tasks.deploy_push.body(DummyContext(), skip_tests=True)

    assert events == ["l10n", "push"]


def test_deploy_push_does_not_push_when_l10n_check_fails(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "tests_run", lambda c: events.append("tests"))

    def fail_l10n(c):
        events.append("l10n")
        raise RuntimeError("l10n failed")

    monkeypatch.setattr(tasks, "docs_l10n_check", fail_l10n)
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append("push"),
    )

    with pytest.raises(RuntimeError, match="l10n failed"):
        tasks.deploy_push.body(DummyContext())

    assert events == ["tests", "l10n"]


def test_deploy_push_does_not_push_when_tests_fail(monkeypatch):
    events = []
    _patch_branches(monkeypatch)

    def fail_tests(c):
        events.append("tests")
        raise RuntimeError("tests failed")

    monkeypatch.setattr(tasks, "tests_run", fail_tests)
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append("push"),
    )

    with pytest.raises(RuntimeError, match="tests failed"):
        tasks.deploy_push.body(DummyContext())

    assert events == ["tests"]


def test_deploy_push_dry_run_does_not_run_tests_or_push(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "tests_run", lambda c: events.append("tests"))
    monkeypatch.setattr(
        tasks,
        "_push_repositories",
        lambda c, main_branch, physics_branch, tags: events.append("push"),
    )

    tasks.deploy_push.body(DummyContext(), dry_run=True)

    assert events == []


def test_deploy_release_runs_tests_before_git_mutations(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(
        tasks,
        "_write_version",
        lambda path, version: events.append(("write", path, version)),
    )
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")
    monkeypatch.setattr(tasks, "tests_run", lambda c: events.append("tests"))
    monkeypatch.setattr(tasks, "docs_l10n_check", lambda c: events.append("l10n"))
    monkeypatch.setattr(tasks, "_create_github_release", lambda c, tag_name: None)
    monkeypatch.setattr(
        tasks,
        "_git",
        lambda c, repo_path, command, hide=False: events.append(
            ("git", repo_path, command)
        )
        or SimpleNamespace(stdout=""),
    )

    tasks.deploy_release.body(DummyContext(), revision=True)

    git_index = next(index for index, event in enumerate(events) if event[0] == "git")
    assert events[:3] == [
        ("write", tasks.MAIN_SETUP_PATH, "1.2.3.5"),
        ("write", tasks.PHYSICS_SETUP_PATH, "1.2.3.5"),
        "tests",
    ]
    assert events.index("tests") < git_index
    assert events.index("l10n") < git_index


@pytest.mark.parametrize("branches_fail", [False, True])
def test_deploy_release_pushes_both_branches_before_publishing_tags(monkeypatch, branches_fail):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(tasks, "_write_version", lambda path, version: None)
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")
    monkeypatch.setattr(tasks, "tests_run", lambda c: None)
    monkeypatch.setattr(tasks, "docs_l10n_check", lambda c: None)
    monkeypatch.setattr(
        tasks,
        "_git",
        lambda c, repo_path, command, hide=False: events.append((repo_path, command))
        or SimpleNamespace(stdout=""),
    )
    monkeypatch.setattr(
        tasks, "_create_github_release", lambda c, tag_name: events.append(("release", tag_name))
    )

    def push_branches(c, main_branch, physics_branch, *, tags):
        assert not tags
        if branches_fail:
            raise RuntimeError("Branch push rejected")
        events.append(("branches",))

    monkeypatch.setattr(tasks, "_push_repositories", push_branches)
    if branches_fail:
        with pytest.raises(RuntimeError, match="Branch push rejected"):
            tasks.deploy_release.body(DummyContext(), revision=True)
        assert not any(command.startswith("push ") for _, command in events)
        assert all(kind != "release" for kind, _ in events)
    else:
        tasks.deploy_release.body(DummyContext(), revision=True)
        assert events[-4:] == [
            ("branches",),
            (tasks.PHYSICS_REPO, "push --no-follow-tags origin refs/tags/v1.2.3.5"),
            (tasks.REPO_ROOT, "push --no-follow-tags origin refs/tags/v1.2.3.5"),
            ("release", "v1.2.3.5"),
        ]


def test_deploy_release_restores_versions_when_tests_fail(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(
        tasks,
        "_write_version",
        lambda path, version: events.append(("write", path, version)),
    )
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")

    def fail_tests(c):
        events.append("tests")
        raise RuntimeError("tests failed")

    monkeypatch.setattr(tasks, "tests_run", fail_tests)
    monkeypatch.setattr(
        tasks,
        "_git",
        lambda c, repo_path, command, hide=False: events.append(
            ("git", repo_path, command)
        ),
    )

    with pytest.raises(RuntimeError, match="tests failed"):
        tasks.deploy_release.body(DummyContext(), revision=True)

    assert events == [
        ("write", tasks.MAIN_SETUP_PATH, "1.2.3.5"),
        ("write", tasks.PHYSICS_SETUP_PATH, "1.2.3.5"),
        "tests",
        ("write", tasks.MAIN_SETUP_PATH, "1.2.3.4"),
        ("write", tasks.PHYSICS_SETUP_PATH, "1.2.3.4"),
    ]


def test_deploy_release_rejects_mismatched_versions_before_writing(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    versions = {
        tasks.MAIN_SETUP_PATH: "1.2.3.4",
        tasks.PHYSICS_SETUP_PATH: "1.2.3.3",
    }
    monkeypatch.setattr(tasks, "_read_version", lambda path: versions[path])
    monkeypatch.setattr(
        tasks,
        "_write_version",
        lambda path, version: events.append(("write", path, version)),
    )

    with pytest.raises(Exception, match="versions differ"):
        tasks.deploy_release.body(DummyContext(), revision=True)

    assert events == []
