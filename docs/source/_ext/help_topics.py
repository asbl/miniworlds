"""Write ``help_topics.json``: what an error message means, and where it is explained.

The browser editor explains the error at the end of a traceback in one sentence
(``src/runtime/explain.ts``). The long version lives in this manual, in
``tutorial/errors.md``: one section per kind of error, each with a fixed anchor
(``error-name``, ``error-indent``, …). Scanning the built pages keeps that
mapping in step with the build instead of hard-coding page names and anchors in
the editor.

The file holds one entry per topic::

    {"error-name": "tutorial/errors.html#error-name"}

Paths are relative to the language root, so ``/de/help_topics.json`` and
``/en/help_topics.json`` name the same topics with the same page names.
"""

import json
import re
from pathlib import Path

INDEX_NAME = "help_topics.json"

# Explicit anchors of the error page, e.g. ``## A word is not known {#error-name}``.
# The prefix keeps page headings, autodoc ids and everything else out.
_ANCHOR_ID = re.compile(r'id="(error-[a-z]+)"')

# The topics the editor can name. A missing one means a section was renamed
# without the editor noticing: its hint would silently lose the link.
REQUIRED_TOPICS = (
    "error-assert",
    "error-attribute",
    "error-file",
    "error-import",
    "error-indent",
    "error-index",
    "error-input",
    "error-key",
    "error-name",
    "error-number",
    "error-recursion",
    "error-self",
    "error-syntax",
    "error-type",
    "error-value",
    "error-zero",
)


def collect(outdir, pages=None) -> dict:
    """Map every error topic to ``<page>#<anchor>`` below ``outdir``.

    A topic documented on two pages keeps the first page in sorted order, so the
    file stays deterministic between builds.
    """
    root = Path(outdir)
    topics: dict[str, str] = {}
    candidates = root.rglob("*.html") if pages is None else (root / name for name in pages)
    for page in sorted(candidates):
        for anchor in _ANCHOR_ID.findall(page.read_text(encoding="utf-8", errors="ignore")):
            topics.setdefault(anchor, f"{page.relative_to(root).as_posix()}#{anchor}")
    return dict(sorted(topics.items()))


def write(outdir, pages=None) -> Path:
    """Write the topic index and return its path.

    Only the ``html`` builder is supported, for the same reason as
    ``api_anchors.write``: a ``dirhtml`` build would write ``tutorial/errors/index.html``
    while the index names ``tutorial/errors.html``.
    """
    target = Path(outdir) / INDEX_NAME
    target.write_text(
        json.dumps(collect(outdir, pages), ensure_ascii=False, indent=0) + "\n",
        encoding="utf-8",
    )
    return target


def problems(outdir) -> list[str]:
    """Return why the topic index next to the built pages is unusable, or an empty list.

    ``invoke docs.check`` runs this after the build: it fails when the hook did
    not write the file, when it is not JSON, when it does not match the pages
    that were just built (stale, truncated or from another builder) or when a
    topic the editor names is missing.
    """
    root = Path(outdir)
    target = root / INDEX_NAME
    if not target.exists():
        return [f"Missing help topic index: {target}"]
    try:
        written = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"{target} is not readable JSON: {error}"]
    if not isinstance(written, dict):
        return [f"{target} does not hold an object of topics"]

    problems = []
    fresh = collect(root)
    missing = sorted(set(fresh) - set(written))
    extra = sorted(set(written) - set(fresh))
    if missing or extra:
        problems.append(
            f"{target} is out of date ({len(missing)} missing, {len(extra)} stale, "
            f"e.g. {(missing or extra)[0]!r}); rebuild the documentation"
        )
    changed = sorted(key for key in set(fresh) & set(written) if fresh[key] != written[key])
    if changed:
        problems.append(
            f"{target} points to another page for {len(changed)} topic(s), "
            f"e.g. {changed[0]!r}"
        )
    absent = [topic for topic in REQUIRED_TOPICS if topic not in written]
    if absent:
        problems.append(f"{target} lacks {absent[0]!r} (and {len(absent) - 1} more)")
    return problems
