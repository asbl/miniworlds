"""Invoke tasks grouped by workflow category.

Primary entry points:

- ``invoke tests.run`` for the full Docker-based test suite
- ``invoke benchmarks.run`` for benchmark groups or individual benchmarks
- ``invoke build.docs`` for a local Sphinx build
- ``invoke build.image`` for the Docker image used by tests and benchmarks
- ``invoke deploy.push`` for the normal branch push workflow with tests first
- ``invoke deploy.release --revision`` for the next release workflow

Release workflow summary:

1. Update the version in both packages; the top ``CHANGELOG.md`` entry must
   already carry the release version.
2. Run the Docker test suite unless ``--skip-tests`` is used.
3. Commit and tag the physics repository.
4. Commit and tag the main repository.
5. Push both branches, then the release tags, unless ``--no-push`` is used.
6. Create the GitHub release from the pushed main-repository tag.

GitHub Actions handle publication after that push step:

- pushing the main repository branch ``main`` triggers docs deployment
- pushing ``v*`` tags triggers this repository's PyPI publish workflow
- ``deploy.release`` creates the corresponding GitHub release entry

``deploy.push`` uses the same Docker test gate before pushing branches or tags.

Legacy flat task names stay available as compatibility aliases while the
grouped interface becomes the documented surface.
"""

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from shlex import quote

from invoke import Collection, task
from invoke.exceptions import Exit

IMAGE = "pygame-tests"
REPO_ROOT = os.path.abspath(os.path.dirname(__file__))
VENV_PYTHON = os.path.join(REPO_ROOT, "venv", "bin", "python")
VENV_BIN = os.path.join(REPO_ROOT, "venv", "bin")
PHYSICS_REPO = os.path.join(REPO_ROOT, "libraries", "physics")
DATA_REPO = os.path.join(REPO_ROOT, "libraries", "miniworlds_data")
MAIN_PROJECT_PATH = os.path.join(REPO_ROOT, "source", "pyproject.toml")
CHANGELOG_PATH = os.path.join(REPO_ROOT, "source", "CHANGELOG.md")
# Compatibility alias for existing tests and external Invoke helpers.
MAIN_SETUP_PATH = MAIN_PROJECT_PATH
PHYSICS_SETUP_PATH = os.path.join(PHYSICS_REPO, "source", "setup.py")
VERSION_PATTERN = re.compile(
    r'(?m)^(?P<pyproject>version\s*=\s*")(?P<pyproject_version>[^"]+)(")'
    r'|(?P<setup>version=")(?P<setup_version>[^"]+)(")'
)
PERFORMANCE_RESULTS = Path(REPO_ROOT) / "test" / "performance" / "results"
DOC_EXAMPLE_TESTS = Path(REPO_ROOT) / "test" / "generated" / "docs_examples"
DOCS_PRIORITY_API_PAGES = (
    "actor",
    "actor_shapes",
    "actor_widgets",
    "appearance",
    "positions_vector",
    "timer",
    "world",
    "world_tiled",
    "world_toolbar",
    "world_manager_sound",
)
# Entry pages, tutorials and the drawing course must render in German.
# Check them alongside the priority API pages.
DOCS_STUDENT_PAGES = (
    "index",
    "api/index",
    "concepts/index",
    "libraries/index",
    "patterns/index",
    "tutorial/02_00_world",
    "tutorial/03_00_actors",
    "tutorial/03_01_actors_position",
    "tutorial/04_00_act",
    "tutorial/04_01_events",
    "tutorial/04_02_messages",
    "tutorial/05_movement",
    "tutorial/06_00_sensors",
    "tutorial/06_01_sensors2",
    "tutorial/07_animations",
    "tutorial/09_timers",
    "tutorial/10_01_status2",
    "tutorial/10_status",
    "tutorial/browser_editor",
    "tutorial/classes_first",
    "tutorial/errors",
    "tutorial/first_world",
    "tutorial/hex_world",
    "tutorial/index",
    "tutorial/objects_first",
    "processing/index",
    "processing/01_first_steps_drawing",
    "processing/02_color_and_contour",
    "processing/03_interactionmd",
    "processing/04_variables",
    "processing/05_movement",
    "processing/06_ifelse",
    "processing/07_loops",
    "processing/08_functions",
    "processing/09_lists",
    "processing/10_image_processing",
)
# The library overview is translated. Individual library manuals are maintained
# in English and are outside the translation gate.
DOCS_TRANSLATED_PAGES = tuple(f"api/{page}" for page in DOCS_PRIORITY_API_PAGES) + DOCS_STUDENT_PAGES
DOCS_DE_API_FORBIDDEN_TEXT = (
    "Add multiple image sources",
    "Broadcast a message",
    "Clickable button widget",
    "Convert a tile position",
    "Create a circle",
    "Create a toolbar button",
    "Create a world",
    "Line thickness",
    "Pixel-based scene",
    "Return all actors",
    "Return whether",
    "Move the actor",
    "Move in a direction",
    "Called once",
    "Create a unit vector",
    "Toolbars are usually",
    "Frames to wait",
    "Play a sound",
    "Path to the sound",
)
# Media and stylesheets the built pages load from ``_static``.
STATIC_REFERENCE_PATTERN = re.compile(
    r'(?:src|href)="(?P<url>[^"#][^"]*_static/[^"]*)"'
)

BENCHMARK_SCRIPTS = {
    "method_caller": "test/performance/profile_method_caller.py",
    "event_dispatch": "test/performance/profile_event_dispatch.py",
    "resource_lookup": "test/performance/profile_resource_lookup.py",
    "actor_logic_collisions": "test/performance/profile_actor_logic_collisions.py",
    "actor_logic_filters": "test/performance/profile_actor_logic_filters.py",
    "actor_logic_filters_cprofile": "test/performance/profile_actor_logic_filters_cprofile.py",
    "actor_logic_mask_collisions": "test/performance/profile_actor_logic_mask_collisions.py",
    "blockable_movement": "test/performance/profile_blockable_movement.py",
    "blockable_movement_cprofile": "test/performance/profile_blockable_movement_cprofile.py",
    "blocking_index": "test/performance/profile_blocking_index.py",
    "image_costume_sizes": "test/performance/profile_image_costume_sizes.py",
    "camera_culling": "test/performance/profile_camera_culling.py",
    "tiled_camera_culling": "test/performance/profile_tiled_camera_culling.py",
    "tiled_many_actors": "test/performance/profile_tiled_many_actors.py",
    "static_scene": "test/performance/profile_static_scene.py",
    "world_queries": "test/performance/profile_world_queries.py",
    "actor_lifecycle": "test/performance/profile_actor_lifecycle.py",
    "collision_communication": "test/performance/profile_collision_communication.py",
    "tiled_spatial_index": "test/performance/profile_tiled_world_spatial_index.py",
}

BENCHMARK_GROUPS = {
    "quick": [
        "method_caller",
        "event_dispatch",
        "resource_lookup",
    ],
    "world": [
        "actor_logic_collisions",
        "actor_logic_filters",
        "actor_logic_mask_collisions",
        "blockable_movement",
        "blocking_index",
        "image_costume_sizes",
        "camera_culling",
        "tiled_camera_culling",
        "tiled_many_actors",
        "static_scene",
        "world_queries",
        "actor_lifecycle",
        "collision_communication",
        "tiled_spatial_index",
    ],
    "cprofile": [
        "actor_logic_filters_cprofile",
        "blockable_movement_cprofile",
    ],
}

BENCHMARK_GROUPS["all"] = [
    name
    for group_name in ("quick", "world", "cprofile")
    for name in BENCHMARK_GROUPS[group_name]
]


def _docker_mounts(results_dir: Path | None = None) -> str:
    mounts = (
        f"-v {REPO_ROOT}/pytest.ini:/app/pytest.ini "
        f"-v {REPO_ROOT}/conftest.py:/app/conftest.py "
        f"-v {REPO_ROOT}/tasks.py:/app/tasks.py "
        f"-v {REPO_ROOT}/source:/app/source "
        f"-v {REPO_ROOT}/libraries/thonny-miniworlds:/app/libraries/thonny-miniworlds "
        f"-v {REPO_ROOT}/test:/app/test "
        f"-v {REPO_ROOT}/libraries/examples:/app/examples "
        f"-v {REPO_ROOT}/libraries/physics/source:/app/physics/source "
        f"-v {REPO_ROOT}/libraries/physics/test:/app/physics/test "
        f"-v {REPO_ROOT}/libraries/miniworlds_data/source:/app/data/source "
        f"-v {REPO_ROOT}/libraries/miniworlds_data/test:/app/data/test "
        f"-v {REPO_ROOT}/libraries/miniworlds_robot/source:/app/robot/source "
        f"-v {REPO_ROOT}/libraries/miniworlds_robot/test:/app/robot/test "
        f"-v {REPO_ROOT}/libraries/miniworlds_turtle/source:/app/turtle/source "
        f"-v {REPO_ROOT}/libraries/miniworlds_turtle/test:/app/turtle/test "
    )
    if results_dir is not None:
        mounts += f"-v {results_dir}:/app/test/performance/results "
    return mounts


def _docker_pythonpath() -> str:
    return (
        "PYTHONPATH=/app/source:/app/physics/source:/app/data/source"
        ":/app/robot/source:/app/turtle/source"
    )


def _local_pythonpath() -> str:
    return (
        f"{REPO_ROOT}/source:{REPO_ROOT}/libraries/physics/source"
        f":{REPO_ROOT}/libraries/miniworlds_data/source"
        f":{REPO_ROOT}/libraries/miniworlds_robot/source"
        f":{REPO_ROOT}/libraries/miniworlds_turtle/source"
    )


def _local_env_prefix() -> str:
    return (
        f"PYTHONPATH={_local_pythonpath()} "
        "SDL_AUDIODRIVER=dummy "
        "MINIWORLDS_TEST_FAST=1"
    )


def _resolve_benchmark_scripts(selection: str) -> list[str]:
    if selection in BENCHMARK_GROUPS:
        return [BENCHMARK_SCRIPTS[name] for name in BENCHMARK_GROUPS[selection]]
    if selection in BENCHMARK_SCRIPTS:
        return [BENCHMARK_SCRIPTS[selection]]
    available = ", ".join(sorted({*BENCHMARK_GROUPS.keys(), *BENCHMARK_SCRIPTS.keys()}))
    raise ValueError(f"Unknown benchmark selection '{selection}'. Available: {available}")


def _validate_release_version(version: str) -> None:
    if not re.fullmatch(r"\d+(?:\.\d+)+", version):
        raise Exit(f"Invalid version '{version}'. Expected dotted numeric format like 3.5.0.1")


def _parse_release_version(version: str) -> list[int]:
    _validate_release_version(version)
    parts = [int(part) for part in version.split(".")]
    if len(parts) > 4:
        raise Exit(
            f"Invalid version '{version}'. Expected up to four numeric parts: major.minor.patch.revision"
        )
    while len(parts) < 4:
        parts.append(0)
    return parts


def _bump_release_version(current_version: str, level: str) -> str:
    indices = {
        "major": 0,
        "minor": 1,
        "patch": 2,
        "revision": 3,
    }
    if level not in indices:
        raise Exit(f"Unknown release level '{level}'")

    parts = _parse_release_version(current_version)
    index = indices[level]
    parts[index] += 1
    for reset_index in range(index + 1, len(parts)):
        parts[reset_index] = 0
    return ".".join(str(part) for part in parts)


def _resolve_release_version(
    current_version: str,
    version: str | None,
    major: bool,
    minor: bool,
    patch: bool,
    revision: bool,
) -> tuple[str, str]:
    selected_levels = [
        level
        for level, enabled in (
            ("major", major),
            ("minor", minor),
            ("patch", patch),
            ("revision", revision),
        )
        if enabled
    ]

    if version and selected_levels:
        raise Exit("Use either --version or exactly one of --major/--minor/--patch/--revision")
    if len(selected_levels) > 1:
        raise Exit("Choose only one of --major, --minor, --patch, or --revision")
    if version:
        _validate_release_version(version)
        return version, "explicit"
    if len(selected_levels) == 1:
        level = selected_levels[0]
        return _bump_release_version(current_version, level), level
    raise Exit("Provide --version or one of --major, --minor, --patch, or --revision")


def _read_version(file_path: str) -> str:
    with open(file_path, encoding="utf-8") as handle:
        content = handle.read()
    match = VERSION_PATTERN.search(content)
    if not match:
        raise Exit(f"Could not find a version string in {file_path}")
    return match.group("pyproject_version") or match.group("setup_version")


def _write_version(file_path: str, version: str) -> None:
    with open(file_path, encoding="utf-8") as handle:
        content = handle.read()

    def replace(match: re.Match) -> str:
        if match.group("pyproject"):
            return f'{match.group("pyproject")}{version}"'
        return f'{match.group("setup")}{version}"'

    updated_content, replacements = VERSION_PATTERN.subn(replace, content, count=1)
    if replacements != 1:
        raise Exit(f"Could not update version in {file_path}")
    with open(file_path, "w", encoding="utf-8") as handle:
        handle.write(updated_content)


def _read_changelog_version(file_path: str) -> str:
    """Read the version heading of the topmost changelog entry."""
    with open(file_path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                _validate_release_version(line)
                return line
    raise Exit(f"Could not find a changelog entry in {file_path}")


def _ensure_changelog_covers_release(file_path: str, version: str) -> None:
    """Require a changelog section for the release version being tagged."""
    changelog_version = _read_changelog_version(file_path)
    if changelog_version != version:
        raise Exit(
            f"CHANGELOG.md top entry is {changelog_version}, but the release targets "
            f"{version}. Add or rename the changelog section for {version} first."
        )


def _git(c, repo_path: str, command: str, hide: bool = False):
    return c.run(f"git -C {quote(repo_path)} {command}", hide=hide)


def _git_stdout(c, repo_path: str, command: str) -> str:
    return _git(c, repo_path, command, hide=True).stdout.strip()


def _ensure_clean_repo(c, repo_path: str, name: str) -> None:
    status = _git_stdout(c, repo_path, "status --short")
    if status:
        raise Exit(f"{name} repository has uncommitted changes:\n{status}")


def _push_branch(c, repo_path: str, branch: str, *, dry_run: bool = False) -> None:
    """Use the same origin ref for the live preflight and the branch push."""
    ref = quote(f"refs/heads/{branch}")
    preview = "--dry-run " if dry_run else ""
    _git(c, repo_path, f"push {preview}--no-follow-tags origin {ref}:{ref}", hide=dry_run)


def _ensure_tag_missing(c, repo_path: str, tag_name: str, name: str) -> None:
    existing_tag = _git_stdout(c, repo_path, f"tag -l {tag_name}")
    if existing_tag:
        raise Exit(f"{name} repository already contains tag {tag_name}")


def _current_branch(c, repo_path: str, name: str) -> str:
    branch = _git_stdout(c, repo_path, "branch --show-current")
    if not branch:
        raise Exit(f"{name} repository is not on a named branch")
    return branch


def _repo_status(c, repo_path: str) -> str:
    return _git_stdout(c, repo_path, "status --short")


def _describe_workflow_automation(main_branch: str, push: bool, tags: bool = True) -> list[str]:
    if not push:
        return ["No GitHub workflow runs until branches and tags are pushed manually."]
    notes = []
    if main_branch == "main":
        notes.insert(
            0,
            "Pushing the main repository branch 'main' triggers .github/workflows/deploy-docs.yml, so docs are rebuilt and deployed automatically.",
        )
    else:
        notes.insert(
            0,
            "Docs deployment only runs from pushes to the main repository branch 'main'. "
            f"The current branch is '{main_branch}', so this release push will not deploy docs automatically.",
        )
    if tags:
        notes.append("Pushed v* tags trigger the PyPI publish workflows in both repositories.")
    else:
        notes.append("Without pushing tags, the PyPI publish workflows are not triggered.")
    return notes


def _push_release_tags(c, repo_path: str) -> None:
    """Push only ``v*`` release tags, never unrelated local tags."""
    tags = _git_stdout(c, repo_path, "tag -l 'v*'").split()
    if not tags:
        return
    refspecs = " ".join(f"refs/tags/{quote(tag)}:refs/tags/{quote(tag)}" for tag in tags)
    _git(c, repo_path, f"push --no-follow-tags origin {refspecs}")


def _push_repositories(c, main_branch: str, physics_branch: str, tags: bool) -> None:
    _push_branch(c, PHYSICS_REPO, physics_branch)
    _push_branch(c, REPO_ROOT, main_branch)
    if tags:
        _push_release_tags(c, PHYSICS_REPO)
        _push_release_tags(c, REPO_ROOT)


def _create_github_release(c, tag_name: str) -> None:
    """Publish the already-pushed main-repository tag as a GitHub release."""
    if shutil.which("gh") is None:
        raise Exit(
            "GitHub CLI ('gh') is required to create a GitHub release. "
            "Install it and authenticate with 'gh auth login'."
        )
    c.run(
        f'cd {REPO_ROOT} && gh release create {tag_name} '
        f'--title "Release {tag_name}" --generate-notes'
    )


def _print_release_plan(
    version: str,
    release_mode: str,
    tag_name: str,
    main_branch: str,
    physics_branch: str,
    current_main_version: str,
    current_physics_version: str,
    main_status: str,
    physics_status: str,
    main_tag_exists: bool,
    physics_tag_exists: bool,
    changelog_version: str,
    skip_tests: bool,
    push: bool,
) -> None:
    print("Release dry-run summary")
    print(f"- Target version: {version}")
    print(f"- Version source: {release_mode}")
    print(f"- Target tag: {tag_name}")
    print(
        f"- CHANGELOG top entry: {changelog_version} "
        f"({'matches target' if changelog_version == version else 'MISMATCH'})"
    )
    print(f"- Main branch: {main_branch}")
    print(f"- Physics branch: {physics_branch}")
    print(f"- Current main version: {current_main_version}")
    print(f"- Current physics version: {current_physics_version}")
    print(f"- Run tests: {'no' if skip_tests else 'yes'}")
    print(f"- Push branches and tags: {'yes' if push else 'no'}")
    print("Planned steps:")
    print("1. Update source/pyproject.toml and libraries/physics/source/setup.py")
    if skip_tests:
        print("2. Skip Docker tests")
    else:
        print("2. Run invoke tests.run")
    print("3. Commit and tag the physics repository")
    print("4. Commit and tag the main repository")
    if push:
        print("5. Push both branches, then the release tags")
        print("6. Create the GitHub release from the main-repository tag")
    else:
        print("5. Skip pushes")
    print("Workflow automation after push:")
    for note in _describe_workflow_automation(main_branch, push, tags=True):
        print(f"- {note}")
    print("Checks:")
    print(f"- Main repo clean: {'yes' if not main_status else 'no'}")
    if main_status:
        print(main_status)
    print(f"- Physics repo clean: {'yes' if not physics_status else 'no'}")
    if physics_status:
        print(physics_status)
    print(f"- Main tag exists already: {'yes' if main_tag_exists else 'no'}")
    print(f"- Physics tag exists already: {'yes' if physics_tag_exists else 'no'}")
    print(
        "- Package versions already aligned: "
        f"{'yes' if current_main_version == current_physics_version else 'no'}"
    )


def _run_deploy_tests(c, skip_tests: bool) -> None:
    if not skip_tests:
        tests_run(c)


def _docker_build_cache_args() -> str:
    """Use the GitHub Actions Docker layer cache when running in CI."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "--cache-from type=gha --cache-to type=gha,mode=max "
    return ""


def _image_python_version(c) -> str | None:
    """Python version an existing test image was built with (None if unknown)."""
    result = c.run(
        f"docker image inspect {IMAGE} --format "
        f"'{{{{ index .Config.Labels \"python_version\" }}}}'",
        hide=True,
        warn=True,
    )
    if result is None or result.failed:
        return None
    return (result.stdout or "").strip() or None


def ensure_test_environment(c, python_version: str = "3.12"):
    """Build the docker image if it is missing or targets another Python."""
    if _image_python_version(c) != python_version:
        build_test_environment(c, python_version=python_version)

def build_test_environment(c, python_version: str = "3.12"):
    """Rebuild the Docker image used by tests and benchmarks."""
    c.run(
        f"docker build {_docker_build_cache_args()}"
        f"--build-arg PYTHON_VERSION={quote(python_version)} -t {IMAGE} ."
    )


def ensure_local_environment(c):
    """Create/update the local venv through prepare.sh."""
    c.run("MINIWORLDS_PREPARE_SKIP_LIST=1 zsh -lc 'source prepare.sh'", pty=True)


def run_pytest_in_container(
    c,
    pytest_args: str,
    rebuild: bool = True,
    extra_env: dict[str, str] | None = None,
):
    """Run pytest inside the docker image against the live source tree."""
    if rebuild:
        build_test_environment(c)
    else:
        ensure_test_environment(c)
    uid = os.getuid()
    gid = os.getgid()
    extra_env_args = ""
    if extra_env:
        extra_env_args = " ".join(f"{key}={value}" for key, value in extra_env.items()) + " "
    c.run(
        f"docker run --rm "
        f"--user {uid}:{gid} "
        f"{_docker_mounts()}"
        f"{IMAGE} env "
        "SDL_AUDIODRIVER=dummy "
        "MINIWORLDS_TEST_FAST=1 "
        "MINIWORLDS_TESTS_IN_DOCKER=1 "
        f"{extra_env_args}"
        f"{_docker_pythonpath()} pytest {pytest_args}"
    )


def run_python_in_container(
    c,
    script_path: str,
    rebuild: bool = False,
    extra_env: dict[str, str] | None = None,
):
    """Run a Python script inside the docker image against the live source tree."""
    if rebuild:
        build_test_environment(c)
    else:
        ensure_test_environment(c)
    uid = os.getuid()
    gid = os.getgid()
    extra_env_args = ""
    if extra_env:
        extra_env_args = " ".join(f"{key}={value}" for key, value in extra_env.items()) + " "
    c.run(
        f"docker run --rm "
        f"--user {uid}:{gid} "
        f"{_docker_mounts()}"
        f"{IMAGE} env "
        "SDL_AUDIODRIVER=dummy "
        "MINIWORLDS_TEST_FAST=1 "
        "MINIWORLDS_TESTS_IN_DOCKER=1 "
        f"{extra_env_args}"
        f"{_docker_pythonpath()} python {script_path}"
    )


def run_python_scripts_in_container(
    c,
    script_paths: list[str],
    rebuild: bool = False,
    results_dir: Path | None = None,
):
    """Run multiple Python scripts sequentially in a single docker container."""
    if rebuild:
        build_test_environment(c)
    else:
        ensure_test_environment(c)
    uid = os.getuid()
    gid = os.getgid()
    commands = " && ".join(f"python {script_path}" for script_path in script_paths)
    c.run(
        f"docker run --rm "
        f"--user {uid}:{gid} "
        f"{_docker_mounts(results_dir)}"
        f"{IMAGE} sh -lc \"export SDL_AUDIODRIVER=dummy MINIWORLDS_TEST_FAST=1 {_docker_pythonpath()} && {commands}\""
    )


def _read_latest_benchmark_results(results_dir: Path) -> dict[str, dict]:
    latest_results = {}
    for latest_path in sorted((results_dir / "benchmarks").glob("*/latest.json")):
        entry = json.loads(latest_path.read_text(encoding="utf-8"))
        latest_results[entry["slug"]] = entry
    return latest_results


def _performance_metric_direction(key: str) -> int:
    if key.endswith("_per_s"):
        return 1
    if key.endswith("_ms"):
        return -1
    return 0


def _format_performance_comparison(
    historical: dict[str, dict],
    current: dict[str, dict],
    benchmark_names: list[str],
) -> str:
    lines = [
        "",
        "Performance comparison against historical latest results",
        "=" * 56,
        f"{'Benchmark / metric':42} {'Historical':>12} {'Current':>12} {'Change':>10}",
        "-" * 80,
    ]
    for benchmark_name in benchmark_names:
        slug = re.sub(r"[^a-z0-9]+", "-", benchmark_name.lower()).strip("-")
        old_entry = historical.get(slug)
        new_entry = current.get(slug)
        if old_entry is None or new_entry is None:
            lines.append(f"{benchmark_name:42} {'missing result':>36}")
            continue

        for key, new_value in new_entry["values"].items():
            direction = _performance_metric_direction(key)
            old_value = old_entry["values"].get(key)
            if (
                direction == 0
                or not isinstance(old_value, (int, float))
                or not isinstance(new_value, (int, float))
                or not old_value
            ):
                continue
            percent = (float(new_value) - float(old_value)) / float(old_value) * 100
            performance_change = percent * direction
            marker = (
                "faster"
                if performance_change > 0
                else "slower"
                if performance_change < 0
                else "same"
            )
            lines.append(
                f"{benchmark_name + ' / ' + key:42} "
                f"{old_value:12.2f} {new_value:12.2f} "
                f"{abs(performance_change):8.1f}% {marker}"
            )
    return "\n".join(lines)


@task(
    name="release",
    help={
        "version": "Release version, for example 3.5.0.1",
        "major": "Bump the major version and reset minor, patch, and revision to 0",
        "minor": "Bump the minor version and reset patch and revision to 0",
        "patch": "Bump the patch version and reset revision to 0",
        "revision": "Bump the revision version",
        "skip_tests": "Skip the Docker test run before committing and tagging",
        "push": "Push both repositories and tags after creating the release",
        "dry_run": "Show the planned release steps and blockers without changing anything",
    },
)
def deploy_release(
    c,
    version=None,
    major=False,
    minor=False,
    patch=False,
    revision=False,
    skip_tests=False,
    push=True,
    dry_run=False,
):
    """Create a synchronized miniworlds/miniworlds-physics release.

    Choose either an explicit ``--version`` or one bump flag from ``--major``,
    ``--minor``, ``--patch``, or ``--revision``. The task updates both package
    versions, requires a matching top entry in ``source/CHANGELOG.md``, runs
    Docker tests unless skipped, commits and tags the physics repository
    first, then the main repository. When pushes are enabled, branches are
    pushed before the ``v*`` release tags and GitHub Actions take over
    publication: pushed ``v*`` tags publish the packages and pushes to main
    deploy the docs.
    """
    main_branch = _current_branch(c, REPO_ROOT, "Main")
    physics_branch = _current_branch(c, PHYSICS_REPO, "Physics")

    current_main_version = _read_version(MAIN_PROJECT_PATH)
    current_physics_version = _read_version(PHYSICS_SETUP_PATH)
    if current_main_version != current_physics_version:
        raise Exit(
            "Main and physics package versions differ before release: "
            f"{current_main_version} != {current_physics_version}"
        )

    version, release_mode = _resolve_release_version(
        current_main_version,
        version,
        major,
        minor,
        patch,
        revision,
    )
    tag_name = f"v{version}"

    main_status = _repo_status(c, REPO_ROOT)
    physics_status = _repo_status(c, PHYSICS_REPO)
    main_tag_exists = bool(_git_stdout(c, REPO_ROOT, f"tag -l {tag_name}"))
    physics_tag_exists = bool(_git_stdout(c, PHYSICS_REPO, f"tag -l {tag_name}"))
    try:
        changelog_version = _read_changelog_version(CHANGELOG_PATH)
    except Exit as error:
        if not dry_run:
            raise
        changelog_version = f"<invalid: {error}>"

    if dry_run:
        _print_release_plan(
            version,
            release_mode,
            tag_name,
            main_branch,
            physics_branch,
            current_main_version,
            current_physics_version,
            main_status,
            physics_status,
            main_tag_exists,
            physics_tag_exists,
            changelog_version,
            skip_tests,
            push,
        )
        # A dry run is a preflight: report the same blocker the real run would.
        if changelog_version != version:
            raise Exit(
                f"CHANGELOG.md top entry is {changelog_version}, but the release "
                f"targets {version}. Add or rename the changelog section for "
                f"{version} first."
            )
        return

    _ensure_clean_repo(c, REPO_ROOT, "Main")
    _ensure_clean_repo(c, PHYSICS_REPO, "Physics")
    _ensure_tag_missing(c, REPO_ROOT, tag_name, "Main")
    _ensure_tag_missing(c, PHYSICS_REPO, tag_name, "Physics")
    _ensure_changelog_covers_release(CHANGELOG_PATH, version)
    if push:
        _push_branch(c, REPO_ROOT, main_branch, dry_run=True)
        _push_branch(c, PHYSICS_REPO, physics_branch, dry_run=True)

    _write_version(MAIN_PROJECT_PATH, version)
    _write_version(PHYSICS_SETUP_PATH, version)

    try:
        _run_deploy_tests(c, skip_tests)
        docs_l10n_check(c)
    except BaseException:
        _write_version(MAIN_PROJECT_PATH, current_main_version)
        _write_version(PHYSICS_SETUP_PATH, current_physics_version)
        raise

    _git(c, PHYSICS_REPO, "add source/setup.py")
    _git(c, PHYSICS_REPO, f'commit -m "Bump version to {version}"')
    _git(c, PHYSICS_REPO, f'tag -a {tag_name} -m "Release {tag_name}"')

    _git(c, REPO_ROOT, "add source/pyproject.toml libraries/physics")
    _git(c, REPO_ROOT, f'commit -m "Bump version to {version}"')
    _git(c, REPO_ROOT, f'tag -a {tag_name} -m "Release {tag_name}"')

    if push:
        for note in _describe_workflow_automation(main_branch, push=True, tags=True):
            print(f"Workflow note: {note}")
        _push_repositories(c, main_branch, physics_branch, tags=False)
        _git(c, PHYSICS_REPO, f"push --no-follow-tags origin refs/tags/{tag_name}")
        _git(c, REPO_ROOT, f"push --no-follow-tags origin refs/tags/{tag_name}")
        _create_github_release(c, tag_name)


@task(
    name="push",
    help={
        "tags": "Also push all local v* release tags in both repositories",
        "skip_tests": "Skip the Docker test run before pushing",
        "dry_run": "Show the planned push steps and workflow effects without changing anything",
    },
)
def deploy_push(c, tags=False, skip_tests=False, dry_run=False):
    """Push the current main and physics branches, optionally including tags.

    This is the normal deploy step when you only want to push existing commits.
    If the main repository branch is ``main``, the docs workflow runs after the
    branch push. PyPI publication only happens when tags are pushed as well.
    A full Docker test run is performed before pushing unless ``--skip-tests``
    is passed, and the locale catalogs are checked so the docs workflow
    cannot fail on missing translations after the push.
    """
    main_branch = _current_branch(c, REPO_ROOT, "Main")
    physics_branch = _current_branch(c, PHYSICS_REPO, "Physics")

    print("Deploy push summary")
    print(f"- Main branch: {main_branch}")
    print(f"- Physics branch: {physics_branch}")
    print(f"- Push tags: {'yes' if tags else 'no'}")
    print(f"- Run tests: {'no' if skip_tests else 'yes'}")
    print("Workflow automation after push:")
    for note in _describe_workflow_automation(main_branch, push=True, tags=tags):
        print(f"- {note}")

    if dry_run:
        return

    _push_branch(c, REPO_ROOT, main_branch, dry_run=True)
    _push_branch(c, PHYSICS_REPO, physics_branch, dry_run=True)
    _run_deploy_tests(c, skip_tests)
    docs_l10n_check(c)
    _push_repositories(c, main_branch, physics_branch, tags=tags)

@task(name="run")
def tests_run(c):
    """Run the full test suite plus the Pyodide browser tests in Docker, rebuilding the image first."""
    run_pytest_in_container(c, "-v")
    tests_pyodide(c)


@task(name="cached")
def tests_cached(c):
    """Run the full test suite against the current image without rebuilding it."""
    run_pytest_in_container(c, "-v", rebuild=False)


@task(name="unit")
def tests_unit(c):
    """Run only the fast unit tests in Docker."""
    run_pytest_in_container(c, "-m unit -v", rebuild=False)


@task(name="thonny")
def tests_thonny(c, network=False, match=""):
    """Validate the Thonny plugin; --network also repairs a disposable venv via PyPI."""
    import shlex
    arguments = "test/unittests/thonny_plugin -v"
    if match:
        arguments += " -k " + shlex.quote(match)
    run_pytest_in_container(c, arguments, rebuild=False,
                            extra_env={"MINIWORLDS_TEST_INSTALLER_NETWORK": "1"} if network else None)


@task(name="thonny-backend")
def tests_thonny_backend(c):
    """Exercise the real Thonny 4.1 backend; downloads disposable test dependencies."""
    import shlex

    ensure_test_environment(c)
    script = (
        "python -m pip install --quiet --no-cache-dir --target /tmp/thonny-test-deps 'thonny==4.1.7' 'setuptools<81' "
        "&& export SDL_AUDIODRIVER=dummy MINIWORLDS_TEST_FAST=1 MINIWORLDS_TESTS_IN_DOCKER=1 "
        f"{_docker_pythonpath()}:/tmp/thonny-test-deps "
        "&& pytest test/unittests/thonny_plugin/test_live_backend.py -v"
    )
    c.run(f"docker run --rm --user {os.getuid()}:{os.getgid()} {_docker_mounts()}{IMAGE} sh -c {shlex.quote(script)}")


@task(name="experiment")
def tests_experiment(c):
    """Check engine experiment API, app lifecycle and mainloop contracts."""
    run_pytest_in_container(c, "test/unittests/worlds/test_experiment.py test/unittests/app/test_app_lifecycle.py test/unittests/worlds/test_mainloop_manager.py -v", rebuild=False)


@task(name="visual")
def tests_visual(c):
    """Run only the screenshot-based visual tests in Docker."""
    run_pytest_in_container(c, "-m visual -v", rebuild=False)


@task(name="generate-baselines")
def tests_generate_baselines(c):
    """Create missing visual baselines in Docker (existing references stay authoritative)."""
    run_pytest_in_container(
        c,
        "-m visual -v",
        rebuild=False,
        extra_env={"MINIWORLDS_GENERATE_BASELINES": "1"},
    )


@task(name="pyodide")
def tests_pyodide(c):
    """Run core browser-runtime tests in Pyodide and headless Chromium in Docker."""
    # Chromium's crashpad handler aborts when HOME is not writable, which is
    # the case for the container's non-root user (HOME=/).
    run_python_in_container(
        c,
        "test/pyodidetests/run.py",
        rebuild=False,
        extra_env={"HOME": "/tmp"},
    )


@task(name="profile")
def tests_profile(c):
    """Show the slowest tests inside Docker without rebuilding the image."""
    run_pytest_in_container(c, "-q --durations=25", rebuild=False)


@task(name="physics")
def tests_physics(c):
    """Run the focused miniworlds_physics integration tests in Docker."""
    run_pytest_in_container(
        c,
        "test/unittests/physics/test_physics_integration.py -q",
        rebuild=False,
    )


@task(name="data")
def tests_data(c):
    """Run the miniworlds_data data-structure visualization tests in Docker."""
    run_pytest_in_container(
        c,
        "data/test -q",
        rebuild=False,
    )


@task(name="docs")
def tests_docs(c):
    """Generate documentation example tests and run them in Docker."""
    docs_generate_example_tests(c)
    run_pytest_in_container(
        c,
        "test/generated/docs_examples -q",
        rebuild=False,
        extra_env={"MINIWORLDS_INCLUDE_DOC_EXAMPLES": "1"},
    )


@task(name="list")
def benchmarks_list(c):
    """List benchmark groups and individual benchmark names."""
    del c
    print("Benchmark groups:")
    for group_name in sorted(BENCHMARK_GROUPS.keys()):
        print(f"- {group_name}: {', '.join(BENCHMARK_GROUPS[group_name])}")
    print("\nIndividual benchmarks:")
    for benchmark_name in sorted(BENCHMARK_SCRIPTS.keys()):
        print(f"- {benchmark_name}: {BENCHMARK_SCRIPTS[benchmark_name]}")


@task(
    name="run",
    help={
        "selection": "Benchmark group or individual benchmark name",
        "rebuild": "Rebuild the Docker image before running the benchmarks",
    },
)
def benchmarks_run(c, selection="quick", rebuild=False):
    """Run a benchmark group or one named benchmark inside Docker.

    Examples:
        invoke benchmarks.run
        invoke benchmarks.run --selection=world
        invoke benchmarks.run --selection=blockable_movement_cprofile
    """
    scripts = _resolve_benchmark_scripts(selection)
    run_python_scripts_in_container(c, scripts, rebuild=rebuild)


@task(name="hotspots")
def benchmarks_hotspots(c):
    """Run the full hotspot profiling suite inside Docker."""
    run_python_scripts_in_container(
        c,
        _resolve_benchmark_scripts("all"),
        rebuild=False,
    )


@task(name="pyodide", help={"check": "Fail when a measurement exceeds performance_budget.json"})
def benchmarks_pyodide(c, check=False):
    """Run everyday performance benchmarks in Pyodide and headless Chromium."""
    flag = "--check" if check else "--performance"
    c.run(f"{sys.executable} test/pyodidetests/run.py {flag}")


@task(name="pyodide-gate")
def tests_pyodide_gate(c):
    """Performance regression gate: Pyodide benchmarks against the recorded budget."""
    run_python_in_container(
        c,
        "test/pyodidetests/run.py --check",
        rebuild=False,
        extra_env={"HOME": "/tmp"},
    )


@task(
    name="analyze",
    help={
        "selection": "Benchmark group or individual benchmark name",
        "rebuild": "Rebuild the Docker image before running the benchmarks",
    },
)
def benchmarks_analyze(c, selection="all", rebuild=False):
    """Run benchmarks in Docker and compare them with historical latest results."""
    scripts = _resolve_benchmark_scripts(selection)
    benchmark_names = [
        name for name, script in BENCHMARK_SCRIPTS.items() if script in scripts
    ]
    historical = _read_latest_benchmark_results(PERFORMANCE_RESULTS)

    with tempfile.TemporaryDirectory(prefix="miniworlds-performance-") as temp_dir:
        analysis_results = Path(temp_dir) / "results"
        shutil.copytree(PERFORMANCE_RESULTS, analysis_results)
        run_python_scripts_in_container(
            c,
            scripts,
            rebuild=rebuild,
            results_dir=analysis_results,
        )
        current = _read_latest_benchmark_results(analysis_results)

    print(_format_performance_comparison(historical, current, benchmark_names))


@task(
    name="single",
    help={
        "name": "Individual benchmark name",
        "rebuild": "Rebuild the Docker image before running the benchmark",
    },
)
def benchmarks_single(c, name, rebuild=False):
    """Run one benchmark by name inside Docker."""
    scripts = _resolve_benchmark_scripts(name)
    run_python_scripts_in_container(c, scripts, rebuild=rebuild)


def _docs_tool_env() -> dict:
    return {
        **os.environ,
        "PATH": os.environ.get("PATH")
        or "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        "SDL_AUDIODRIVER": "dummy",
        "SDL_VIDEODRIVER": "dummy",
        "PYGAME_HIDE_SUPPORT_PROMPT": "1",
    }


def _docs_tool_paths() -> tuple:
    return (
        shutil.which("sphinx-build", path=VENV_BIN) or "sphinx-build",
        shutil.which("sphinx-intl", path=VENV_BIN) or "sphinx-intl",
    )


@task(name="docs")
def docs_build(c):
    """Build the multilingual Sphinx documentation locally.

    Deployment is not handled here. After ``deploy.release`` pushes the main
    branch, ``.github/workflows/deploy-docs.yml`` rebuilds and deploys the docs
    automatically.
    """
    with c.cd("docs"):
        build_dir = "build"
        sphinx_build, sphinx_intl = _docs_tool_paths()
        docs_env = _docs_tool_env()

        if os.path.exists(build_dir):
            shutil.rmtree(build_dir)
        os.makedirs(build_dir, exist_ok=True)

        c.run(
            f"{sphinx_build} -b gettext source build/gettext",
            env=docs_env,
            shell="/bin/bash",
        )
        c.run(
            f"{sphinx_intl} update -j 1 -p build/gettext -l en -l de",
            shell="/bin/bash",
        )
        c.run(f"{sphinx_intl} build", shell="/bin/bash")
        c.run(
            f"{sphinx_build} -b html -D language=en source build/html/en",
            env=docs_env,
            shell="/bin/bash",
        )
        c.run(
            f"{sphinx_build} -b html -D language=de source build/html/de",
            env=docs_env,
            shell="/bin/bash",
        )


def _catalog_problems(po_path: Path) -> list[str]:
    """Return the untranslated and fuzzy messages of a German catalog.

    Type annotation messages are locale-independent code strings whose
    rendering depends on the Python and sphinx_autodoc_typehints versions, so
    they are exempt from both checks: Sphinx falls back to the msgid, which is
    the correct output in every environment.
    """
    from babel.messages.pofile import read_po

    if not po_path.exists():
        return [f"Missing German catalog: {po_path}"]

    with po_path.open(encoding="utf-8") as handle:
        catalog = read_po(handle)
    problems = []
    untranslated = [
        message.id
        for message in catalog
        if message.id
        and not message.string
        and not message.id.startswith(":sphinx_autodoc_typehints_type:")
    ]
    if untranslated:
        problems.append(
            f"{po_path}: {len(untranslated)} untranslated message(s), "
            f"e.g. {untranslated[0]!r}"
        )
    fuzzy = [
        message.id
        for message in catalog
        if message.id
        and message.fuzzy
        and not message.id.startswith(":sphinx_autodoc_typehints_type:")
    ]
    if fuzzy:
        problems.append(
            f"{po_path}: {len(fuzzy)} fuzzy message(s) that render as "
            f"English in the German docs, e.g. {fuzzy[0]!r}"
        )
    return problems


def _static_reference_problems(html_root: Path) -> list[str]:
    """Check that every ``_static`` file the built pages reference exists.

    Images and videos in docstrings and pages are plain relative paths such as
    ``../_static/wall.png``. They are written for the page depth they appear
    at, so a docstring that is rendered one directory deeper (a library page
    below ``libraries/`` instead of an ``api/`` page) leaves a dead link in
    both language builds. This resolves each reference against the page it
    appears in, so a wrong depth or a deleted file fails ``docs.check``
    instead of shipping.
    """
    problems = []
    for language in ("de", "en"):
        language_root = html_root / language
        if not language_root.exists():
            problems.append(f"Missing build output: {language_root}")
            continue
        for page in sorted(language_root.rglob("*.html")):
            relative = page.relative_to(language_root)
            if relative.parts[0] in ("_modules", "_sources", "_static"):
                # Source listings and theme assets repeat code text and
                # unresolved theme macros; they are not page links.
                continue
            html = page.read_text(encoding="utf-8")
            for match in STATIC_REFERENCE_PATTERN.finditer(html):
                url = match.group("url")
                if url.startswith(("/", "#", "http:", "https:", "//")) or "{{" in url:
                    continue
                target = (page.parent / url.split("#")[0].split("?")[0]).resolve()
                if not target.exists():
                    problems.append(
                        f"{page.relative_to(html_root).as_posix()}: "
                        f"missing file referenced as {url!r}"
                    )
    return problems


def _editor_index_problems(html_root: Path) -> list[str]:
    """Check the two indexes the browser editor reads against the pages next to them.

    They are written during the build by the extensions in ``docs/source/_ext``:
    ``api_anchors.py`` maps every documented engine object, ``help_topics.py``
    every section of the error page. This compares each file with a fresh scan
    of the same pages, so a broken hook, a stale build or a renamed page fails
    ``docs.check`` instead of reaching the editor as a dead link.
    """
    problems = []
    for name in ("api_anchors", "help_topics"):
        spec = importlib.util.spec_from_file_location(
            name, Path(REPO_ROOT) / "docs" / "source" / "_ext" / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        problems.extend(module.problems(html_root))
    return problems


@task(name="check")
def docs_check(c):
    """Check the built documentation, its media, catalogs and the anchor index."""
    del c

    problems = []
    for page in DOCS_TRANSLATED_PAGES:
        po_path = Path("docs") / "source" / "locales" / "de" / "LC_MESSAGES" / f"{page}.po"
        problems.extend(_catalog_problems(po_path))

        html_path = Path("docs") / "build" / "html" / "de" / f"{page}.html"
        if not html_path.exists():
            problems.append(f"Missing German HTML page: {html_path}")
            continue
        if not page.startswith("api/"):
            continue
        html = html_path.read_text(encoding="utf-8")
        matches = [text for text in DOCS_DE_API_FORBIDDEN_TEXT if text in html]
        if matches:
            problems.append(
                f"{html_path} still contains untranslated API text: "
                + ", ".join(matches)
            )

    html_root = Path("docs") / "build" / "html"
    problems.extend(_static_reference_problems(html_root))
    index_problems = _editor_index_problems(html_root / "de") + _editor_index_problems(html_root / "en")
    problems.extend(index_problems)
    if not index_problems:
        for name in ("api_anchors.json", "help_topics.json"):
            de = json.loads((html_root / "de" / name).read_text(encoding="utf-8"))
            en = json.loads((html_root / "en" / name).read_text(encoding="utf-8"))
            if de != en:
                problems.append(f"German and English {name} differ; the editor shares one index")

    if problems:
        raise Exit("Documentation check failed: " + "; ".join(problems))


@task(name="l10n-check")
def docs_l10n_check(c):
    """Refresh locale catalogs and fail if tracked translations are missing.

    Rebuilds the gettext templates and updates the ``.po`` catalogs exactly
    like ``build.docs`` does in the docs workflow, then fails if a German
    catalog of ``DOCS_TRANSLATED_PAGES`` contains untranslated or fuzzy
    messages (fuzzy messages render as English in the German docs). That list
    holds the priority API pages, the documentation entry pages, tutorials
    and the drawing course. Run this after changing docstrings or
    ``docs/source`` pages: it catches missing translations before a push turns
    the docs workflow red.

    On failure the refreshed catalogs are left in place so the new messages
    can be translated and committed. On success the catalogs are restored if
    the working tree was clean before the check, so only timestamp churn from
    the regeneration is discarded.
    """
    sphinx_build, sphinx_intl = _docs_tool_paths()
    for tool in (sphinx_build, sphinx_intl):
        if shutil.which(tool) is None:
            raise Exit(
                f"{tool} not found. Install the docs toolchain first: "
                "pip install -r requirements-docs.txt"
            )

    locales_path = "docs/source/locales"
    was_clean = not _git_stdout(c, REPO_ROOT, f"status --short -- {locales_path}")

    with c.cd("docs"):
        c.run(
            f"{sphinx_build} -b gettext source build/gettext",
            env=_docs_tool_env(),
            shell="/bin/bash",
        )
        c.run(
            f"{sphinx_intl} update -j 1 -p build/gettext -l en -l de",
            shell="/bin/bash",
        )

    problems = []
    for page in DOCS_TRANSLATED_PAGES:
        po_path = Path("docs") / "source" / "locales" / "de" / "LC_MESSAGES" / f"{page}.po"
        problems.extend(_catalog_problems(po_path))

    if problems:
        raise Exit(
            "Locale catalogs are out of date. The refreshed catalogs are in "
            f"{locales_path}: translate the new German messages and commit "
            "them, then run this check again. Problems: " + "; ".join(problems)
        )

    if was_clean:
        _git(c, REPO_ROOT, f"checkout -- {locales_path}")


@task(name="examples")
def docs_generate_example_tests(c):
    """Generate pytest cases from Python code blocks in docs/source."""
    del c
    from test.docs.generate_doc_example_tests import generate_doc_example_tests

    examples, skipped = generate_doc_example_tests(DOC_EXAMPLE_TESTS)
    print(
        f"Generated {len(examples)} documentation example tests in {DOC_EXAMPLE_TESTS}; "
        f"skipped {len(skipped)} non-standalone snippets"
    )


@task(name="test-examples")
def docs_test_examples(c):
    """Generate and run pytest cases for documentation Python examples in Docker."""
    docs_generate_example_tests(c)
    run_pytest_in_container(
        c,
        "test/generated/docs_examples -q",
        rebuild=False,
        extra_env={"MINIWORLDS_INCLUDE_DOC_EXAMPLES": "1"},
    )


@task(
    name="image",
    help={"python_version": "Python version of the base image, for example 3.10"},
)
def build_image(c, python_version="3.12"):
    """Rebuild the Docker image used by test and benchmark tasks."""
    build_test_environment(c, python_version=python_version)


@task(name="prepare")
def env_prepare(c):
    """Create/update the local venv via prepare.sh."""
    ensure_local_environment(c)


@task(name="check")
def env_check(c):
    """Verify the local venv and physics imports."""
    ensure_local_environment(c)
    c.run(
        f"{_local_env_prefix()} {VENV_PYTHON} - <<'PY'\n"
        "import sys\n"
        "import pygame\n"
        "import pymunk\n"
        "import miniworlds\n"
        "import miniworlds_physics\n"
        "print(sys.executable)\n"
        "print(f'pygame {pygame.__version__}')\n"
        "print('pymunk ok')\n"
        "print('miniworlds ok')\n"
        "print(f'miniworlds_physics exports {miniworlds_physics.__all__}')\n"
        "PY",
        pty=True,
    )


@task(name="shell")
def container_shell(c):
    """Start an interactive shell in the test Docker image."""
    c.run(f"docker run --rm -it {IMAGE} bash")


@task(name="cleanup")
def container_cleanup(c):
    """Remove unused Docker images and containers."""
    c.run("docker system prune -f")


@task(name="x11")
def container_x11(c):
    """Start the Docker image with X11 forwarding for graphical debugging."""
    c.run("xhost +local:root")
    c.run(
        f"docker run --rm -it "
        f"-e DISPLAY=$DISPLAY "
        f"-v /tmp/.X11-unix:/tmp/.X11-unix "
        f"{IMAGE} bash"
    )
    c.run("xhost -local:root")


@task(name="local")
def build_local(c):
    """Install the main package from source/ in editable mode."""
    c.run("cd source && pip install -e .")


@task(name="physics")
def build_physics(c):
    """Install the physics package from libraries/physics/source in editable mode."""
    c.run("cd libraries/physics/source && pip install -e .")


@task(name="data")
def build_data(c):
    """Install the miniworlds_data package from libraries/miniworlds_data/source."""
    c.run("cd libraries/miniworlds_data/source && pip install -e .")


@task(name="checkout")
def examples_checkout(c):
    """Initialize and update the examples submodule recursively."""
    c.run("cd libraries/examples && git submodule update --init --recursive")


deploy = Collection("deploy")
deploy.add_task(deploy_release, default=True)
deploy.add_task(deploy_push)

tests = Collection("tests")
tests.add_task(tests_run, default=True)
tests.add_task(tests_cached)
tests.add_task(tests_unit)
tests.add_task(tests_thonny)
tests.add_task(tests_thonny_backend)
tests.add_task(tests_experiment)
tests.add_task(tests_visual)
tests.add_task(tests_generate_baselines)
tests.add_task(tests_pyodide)
tests.add_task(tests_pyodide_gate)
tests.add_task(tests_profile)
tests.add_task(tests_physics)
tests.add_task(tests_docs)
tests.add_task(tests_data)

benchmarks = Collection("benchmarks")
benchmarks.add_task(benchmarks_run, default=True)
benchmarks.add_task(benchmarks_list)
benchmarks.add_task(benchmarks_hotspots)
benchmarks.add_task(benchmarks_analyze)
benchmarks.add_task(benchmarks_pyodide)
benchmarks.add_task(benchmarks_single)

build = Collection("build")
build.add_task(build_local, default=True)
build.add_task(build_image)
build.add_task(docs_build)
build.add_task(build_physics)
build.add_task(build_data)

env = Collection("env")
env.add_task(env_prepare, default=True)
env.add_task(env_check)

container = Collection("container")
container.add_task(container_shell, default=True)
container.add_task(container_cleanup)
container.add_task(container_x11)

examples = Collection("examples")
examples.add_task(examples_checkout, default=True)

docs = Collection("docs")
docs.add_task(docs_generate_example_tests, default=True)
docs.add_task(docs_check)
docs.add_task(docs_l10n_check)
docs.add_task(docs_test_examples)

ns = Collection()
ns.add_collection(deploy)
ns.add_collection(tests)
ns.add_collection(benchmarks)
ns.add_collection(build)
ns.add_collection(env)
ns.add_collection(container)
ns.add_collection(examples)
ns.add_collection(docs)

# Compatibility aliases for the previous flat task surface.
ns.add_task(deploy_release, name="release")
ns.add_task(deploy_push, name="push")
ns.add_task(tests_run, name="run_tests")
ns.add_task(tests_cached, name="run_tests_cached")
ns.add_task(tests_unit, name="run_unit_tests")
ns.add_task(tests_visual, name="run_visual_tests")
ns.add_task(tests_pyodide, name="run_pyodide_tests")
ns.add_task(tests_profile, name="profile_tests")
ns.add_task(tests_physics, name="run_physics_tests")
ns.add_task(tests_data, name="run_data_tests")
ns.add_task(tests_docs, name="run_doc_example_tests")
ns.add_task(build_image, name="image")
ns.add_task(env_prepare, name="prepare")
ns.add_task(env_check, name="check_env")
ns.add_task(benchmarks_list, name="list_benchmarks")
ns.add_task(benchmarks_single, name="run_benchmark")
ns.add_task(benchmarks_run, name="run_benchmarks")
ns.add_task(benchmarks_hotspots, name="profile_hotspots")
ns.add_task(benchmarks_analyze, name="analyze_performance")
ns.add_task(benchmarks_pyodide, name="profile_pyodide")
ns.add_task(container_shell, name="debug")
ns.add_task(container_cleanup, name="cleanup")
ns.add_task(container_x11, name="debug_x11")
ns.add_task(build_local, name="build_local")
ns.add_task(build_physics, name="build_physics")
ns.add_task(build_data, name="build_data")
ns.add_task(docs_build, name="make_docs")
ns.add_task(docs_build, name="docs_build")
ns.add_task(docs_check, name="check_docs")
ns.add_task(docs_l10n_check, name="check_docs_l10n")
ns.add_task(docs_generate_example_tests, name="generate_doc_example_tests")
ns.add_task(docs_test_examples, name="test_doc_examples")
ns.add_task(examples_checkout, name="checkout_examples")
