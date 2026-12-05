# Development

## Setup development

1. Source `prepare.sh`

## Run tests

Run all tests with the canonical Docker path:

```sh
invoke tests.run
```

For repeated local development runs without rebuilding the image:

```sh
invoke tests.cached
```

If `invoke` is unavailable, run the equivalent Docker command from
[tasks.py](tasks.py).

Run a focused test through the Docker test path as well. Do not call `pytest`
directly from the host environment; use an Invoke task or open a Docker shell
through Invoke when you need an interactive focused run.

Example:

```sh
invoke tests.unit
```

Run visual tests through Docker too:

```sh
invoke tests.visual
```

Run the browser-runtime smoke tests with Pyodide and headless Chromium:

```sh
invoke tests.pyodide
```

Unit tests are grouped by domain under `test/unittests/<area>/`.

Task categories in [tasks.py](tasks.py):

- `tests.*`: Docker-based validation tasks; `tests.generate-baselines` creates
  missing visual references in Docker (`MINIWORLDS_GENERATE_BASELINES=1`)
- `benchmarks.*`: benchmark and profiling scripts
- `build.docs`: local Sphinx build
- `docs.l10n-check`: locale catalog freshness and translation gate
- `build.image`: rebuild the shared Docker image for tests and benchmarks
- `deploy.push`: normal branch push workflow, optional with tags
- `deploy.release`: version bump, commit, tag, and optional
  push workflow
- `build.local` and `build.physics`: editable package installs
- `container.*`, `examples.checkout`: local utility tasks

Legacy flat task names still exist as compatibility aliases, but the grouped
names above are now the documented interface.

## Release and Docs

Build the documentation locally:

```sh
invoke build.docs
```

Check that the German locale catalogs are complete before pushing:

```sh
invoke docs.l10n-check
```

The check regenerates the catalogs the same way the docs workflow does and
fails if a tracked page has untranslated or fuzzy messages (fuzzy messages
render as English in the German docs). Tracked are the priority API pages from
`DOCS_PRIORITY_API_PAGES` and the pages a pupil reads first from
`DOCS_STUDENT_PAGES`: the tutorials and the drawing course. `deploy.push` and
`deploy.release` run it automatically before pushing, and the docs workflow runs
`invoke docs.check` after `invoke build.docs`, which checks the same catalogs
against the built German pages. When you change
docstrings or `docs/source` pages, new messages usually appear in
`docs/source/locales/de/LC_MESSAGES`: translate them and commit the updated
catalogs, otherwise the docs deploy workflow fails after the push.

The pages under `docs/source/libraries/` are English-only: their German catalogs
are stale (875 of 877 messages untranslated) and the gate does not cover them.
Whoever translates those pages widens `DOCS_TRANSLATED_PAGES` in the same
change. Note that `invoke docs` without a subcommand runs the example-test
generator, not the build — the build is `invoke build.docs`.

Create a release or preview it first:

```sh
invoke deploy.push
invoke deploy.push --tags
invoke deploy.release --revision
invoke deploy.release --patch --dry-run
invoke deploy.release --version=3.5.0.1
```

Upload new version to PyPI:

`deploy.release` accepts either an explicit `--version` or exactly one bump
flag:

- `--major`: next version like `4.0.0.0`
- `--minor`: next version like `3.6.0.0`
- `--patch`: next version like `3.5.1.0`
- `--revision`: next version like `3.5.0.6`

It synchronizes the version in both packages, runs the Docker test suite,
creates the commits and tags in the physics repository and the main
repository, and then pushes both branches before publishing the tags, unless
`--no-push` is used. After the main tag is pushed, it creates the matching
GitHub Release with generated release notes.

For a normal deploy without a version bump, use `deploy.push`. It pushes the
current branches in the main and physics repositories and can optionally push
all tags with `--tags`. The push preflight for both commands checks the current
branch refs on `origin` and allows fast-forward pushes.

After the push step, GitHub Actions handle deployment automatically:

- pushing the main repository branch `main` triggers [deploy-docs.yml](.github/workflows/deploy-docs.yml)
- pushing `v*` tags triggers the PyPI publish workflow in this repository
  (`.github/workflows/publish_to-pypi.yml`); `miniworlds-physics` is released
  from its own repository

There is no manual docs upload task in `tasks.py`; docs deployment is owned
by the GitHub workflow.

## Documentation for pupils

Pupils read the German documentation; the English pages are the source
language. Write pages and docstrings in English, translate them in
`docs/source/locales/de/LC_MESSAGES` and let `invoke docs.l10n-check` catch what
is missing. Three rules keep the pages consistent with the browser editor in
`asbl/miniworlds-editor`:

- **The first docstring line is a pupil sentence.** `miniworlds.tools.api_index`
  shows it as the completion hint and as the editor's reference line, so keep
  it to one short sentence (at most 140 characters) without cross references.
  Rewording it breaks the German reference silently: the editor maps German
  text to the exact English line in `src/api/docs.de.ts`, generated by its
  `scripts/api-docs.mjs` from these `.po` catalogs.
- **Anchors are part of the interface.** The editor links to autodoc anchors
  such as `api/world.html#miniworlds.worlds.world.World.add_costume`. Renaming
  a public class, method or property moves its anchor; renaming a page file
  moves every anchor on that page. Check the links in the editor before such a
  rename. `api_index` therefore also reports `qualname`, the dotted class path
  that prefixes the anchor of the class and of every member.
- **Name the word the pupil sees and the API name.** The editor UI says
  „Aussehen“ and „Figur“ where the API says `costume` and `Actor`. New text
  names both, for example „Aussehen (`costume`)“, so a pupil can connect the
  two without a glossary.

`docs/source/tutorial/browser_editor.md` is the page that introduces the
editor; its German catalog is checked like the other tutorial pages.

### The anchor index for the editor

Every HTML build writes `api_anchors.json` next to the pages, once per language
(`docs/build/html/de/api_anchors.json`). It maps the dotted object path to the
page and anchor that document it:

```json
{"miniworlds.actors.actor.Actor.add_costume": "api/actor.html#miniworlds.actors.actor.Actor.add_costume"}
```

`docs/source/_ext/api_anchors.py` builds it from the ids autodoc writes, so a
moved member or a renamed page changes the file with the build instead of
breaking the editor silently. Two consequences for pages:

- A class documented with `:noindex:` gets no anchor, and none of its members
  do either; the editor shows no link for them.
- Members hidden by `_skip_internal_member` in `docs/source/conf.py` have no
  entry. They stay usable in completion but are not linkable.

`invoke docs.check` compares the file with a fresh scan of the pages that were
just built, for both languages, and fails when the index is missing, is not
JSON, is out of date or lacks the anchors for `Actor` and `World`. The index
assumes the `html` builder: its page names are `api/actor.html`, while `dirhtml`
writes `api/actor/index.html`. The docs
workflow runs it right after the build, so a broken hook cannot reach the editor
as a dead link. The index holds engine classes only; sub-library objects
(`miniworlds_data`, `miniworlds_physics`, …) are not in it, because
`api_index` does not know them.

The editor reads the file once per session and falls back to plain text when an
entry is missing, so an engine release without a docs deploy never produces a
broken link.

### The topic index for the error help

`tutorial/errors.md` explains one kind of error message per section. Every
section carries an explicit anchor (`{#error-name}` on the line above the
heading, via the `attrs_block` extension), and every HTML build writes
`help_topics.json` next to the pages:

```json
{"error-name": "tutorial/errors.html#error-name"}
```

The editor derives the topic from the exception type of a traceback
(`NameError` → `error-name`, a missing `self` → `error-self`, …) and links its
hint line there. `docs/source/_ext/help_topics.py` keeps the list of the 16
topics the editor names; `invoke docs.check` fails when a section is renamed,
removed or moved to another page — otherwise the hint would lose its link
without anyone noticing. The anchors are language-independent on purpose: the
German page carries the same ids, so one topic index serves both.

When you add a section, add its anchor to `REQUIRED_TOPICS` and to the editor's
mapping; a topic without a section breaks `docs.check`, which is the intended
direction.

## Repository boundaries

This checkout owns the Python engine, its documentation and desktop/Pyodide validation.
The browser editor is developed in `asbl/miniworlds-editor`; classroom APIs, administration,
storage and deployment are developed in `asbl/miniworlds-editor-backend`.
The backend was extracted with its history and is no longer built or tested here.
Editor/backend compatibility and their joint browser tests run in those two repositories.
The engine's Pyodide platform adapter and browser-runtime tests remain here.
