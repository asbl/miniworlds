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
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: "1.2.3.5")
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
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: "1.2.3.5")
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
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: "1.2.3.5")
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


def test_read_changelog_version_returns_top_entry():
    with open(tasks.CHANGELOG_PATH, encoding="utf-8") as handle:
        first_line = next(line.strip() for line in handle if line.strip())
    assert tasks._read_changelog_version(tasks.CHANGELOG_PATH) == first_line


def test_deploy_release_requires_matching_changelog_entry(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: "9.9.9.9")
    monkeypatch.setattr(
        tasks,
        "_write_version",
        lambda path, version: events.append(("write", path, version)),
    )
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")

    with pytest.raises(Exception, match="CHANGELOG"):
        tasks.deploy_release.body(DummyContext(), revision=True)

    assert events == []


def test_push_release_tags_pushes_only_v_tags(monkeypatch):
    commands = []
    monkeypatch.setattr(
        tasks, "_git_stdout", lambda c, repo_path, command: "v1.0.0\nv4.4.0.18\n"
    )
    monkeypatch.setattr(
        tasks,
        "_git",
        lambda c, repo_path, command, hide=False: commands.append(command)
        or SimpleNamespace(stdout=""),
    )

    tasks._push_release_tags(DummyContext(), tasks.REPO_ROOT)

    assert commands == [
        "push --no-follow-tags origin "
        "refs/tags/v1.0.0:refs/tags/v1.0.0 refs/tags/v4.4.0.18:refs/tags/v4.4.0.18"
    ]


def test_push_release_tags_skips_when_no_release_tags(monkeypatch):
    commands = []
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")
    monkeypatch.setattr(
        tasks,
        "_git",
        lambda c, repo_path, command, hide=False: commands.append(command)
        or SimpleNamespace(stdout=""),
    )

    tasks._push_release_tags(DummyContext(), tasks.REPO_ROOT)

    assert commands == []


def test_push_repositories_with_tags_uses_release_tags_only(monkeypatch):
    calls = []
    monkeypatch.setattr(
        tasks,
        "_push_branch",
        lambda c, repo_path, branch, *, dry_run=False: calls.append(("branch", branch)),
    )
    monkeypatch.setattr(
        tasks, "_push_release_tags", lambda c, repo_path: calls.append(("tags", repo_path))
    )

    tasks._push_repositories(DummyContext(), "main", "physics-main", tags=True)

    assert calls == [
        ("branch", "physics-main"),
        ("branch", "main"),
        ("tags", tasks.PHYSICS_REPO),
        ("tags", tasks.REPO_ROOT),
    ]


def test_build_image_passes_python_version(monkeypatch):
    seen = []
    monkeypatch.setattr(
        tasks, "build_test_environment", lambda c, python_version="3.12": seen.append(python_version)
    )

    tasks.build_image.body(DummyContext(), python_version="3.10")
    tasks.build_image.body(DummyContext())

    assert seen == ["3.10", "3.12"]


def test_docker_build_cache_args_only_in_github_actions(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert tasks._docker_build_cache_args() == ""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert "type=gha" in tasks._docker_build_cache_args()


def test_deploy_release_dry_run_blocks_on_changelog_mismatch(monkeypatch):
    events = []
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: "9.9.9.9")
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")
    monkeypatch.setattr(tasks, "_write_version", lambda path, version: events.append(("write", path)))
    monkeypatch.setattr(tasks, "_print_release_plan", lambda *args, **kwargs: None)

    with pytest.raises(Exception, match="CHANGELOG"):
        tasks.deploy_release.body(DummyContext(), revision=True, dry_run=True)

    assert events == []


def test_deploy_release_dry_run_tolerates_invalid_changelog_entry(monkeypatch):
    _patch_branches(monkeypatch)
    monkeypatch.setattr(tasks, "_read_version", lambda path: "1.2.3.4")
    monkeypatch.setattr(tasks, "_read_changelog_version", lambda path: _raise_exit())
    monkeypatch.setattr(tasks, "_repo_status", lambda c, repo_path: "")
    monkeypatch.setattr(tasks, "_git_stdout", lambda c, repo_path, command: "")
    monkeypatch.setattr(tasks, "_print_release_plan", lambda *args, **kwargs: None)

    with pytest.raises(Exception, match="CHANGELOG"):
        tasks.deploy_release.body(DummyContext(), revision=True, dry_run=True)


def _raise_exit():
    raise tasks.Exit("Invalid version 'nonsense'.")


def test_image_python_version_parses_the_label(monkeypatch):
    monkeypatch.setattr(
        tasks,
        "_image_python_version",
        lambda c: "3.12",
    )
    calls = []
    monkeypatch.setattr(
        tasks,
        "build_test_environment",
        lambda c, python_version="3.12": calls.append(python_version),
    )

    tasks.ensure_test_environment(DummyContext(), python_version="3.12")
    assert calls == []

    tasks.ensure_test_environment(DummyContext(), python_version="3.10")
    assert calls == ["3.10"]


def test_image_python_version_reads_the_docker_label(monkeypatch):
    class Result:
        failed = False
        stdout = "3.10\n"

    class ContextWithRun:
        def __init__(self):
            self.command = None

        def run(self, command, hide=False, warn=False):
            self.command = command
            return Result()

    context = ContextWithRun()
    assert tasks._image_python_version(context) == "3.10"
    assert "Config.Labels" in context.command


def test_image_python_version_returns_none_without_label(monkeypatch):
    class Result:
        failed = True
        stdout = ""

    class ContextWithRun:
        def run(self, command, hide=False, warn=False):
            return Result()

    assert tasks._image_python_version(ContextWithRun()) is None
