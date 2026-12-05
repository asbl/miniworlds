"""Write ``api_anchors.json``: every documented engine object and the page that shows it.

The browser editor (``asbl/miniworlds-editor``) links its reference panel and its
error help into this manual, so it needs to know which page documents, say,
``Actor.add_costume``. Autodoc ids are the dotted object paths; scanning the
built pages keeps that mapping in step with the build instead of hard-coding
page names in the editor.

The file holds one entry per object::

    {"miniworlds.actors.actor.Actor.add_costume": "api/actor.html#miniworlds.actors.actor.Actor.add_costume"}

Paths are relative to the language root, so ``/de/api_anchors.json`` and
``/en/api_anchors.json`` describe the same objects with the same page names.
Sub-libraries (``miniworlds_data``, ``miniworlds_physics``, …) are not part of
the index: ``miniworlds.tools.api_index`` only knows ``Actor`` and ``World``
classes of the engine, and the anchor pattern deliberately needs a dot after
``miniworlds`` so page headings stay out.
"""
import json
import re
from pathlib import Path

INDEX_NAME = "api_anchors.json"

# Autodoc anchors are the dotted object path, e.g. ``miniworlds.worlds.world.World.act``.
# Page headings use plain slugs, so anchoring on a dot keeps them out.
_ANCHOR_ID = re.compile(r'id="(miniworlds\.[\w.]*)"')

# Entries the editor needs for its two main panels. They guard against a build
# that writes a formally consistent but empty index (autodoc stopped writing
# ids, pattern changed): the freshness check alone cannot see that.
REQUIRED_ANCHORS = (
    "miniworlds.actors.actor.Actor",
    "miniworlds.actors.actor.Actor.add_costume",
    "miniworlds.worlds.world.World",
    "miniworlds.worlds.world.World.act",
)


def collect(outdir, pages=None) -> dict:
    """Map every documented engine anchor to ``<page>#<anchor>`` below ``outdir``.

    A member documented on two pages keeps the first page in sorted order, so the
    file stays deterministic between builds.
    """
    root = Path(outdir)
    anchors: dict[str, str] = {}
    candidates = root.rglob("*.html") if pages is None else (root / name for name in pages)
    for page in sorted(candidates):
        for anchor in _ANCHOR_ID.findall(page.read_text(encoding="utf-8", errors="ignore")):
            anchors.setdefault(anchor, f"{page.relative_to(root).as_posix()}#{anchor}")
    return dict(sorted(anchors.items()))


def write(outdir, pages=None) -> Path:
    """Write the anchor index and return its path.

    Only the ``html`` builder is supported: its ids are the dotted object paths
    and its page names are ``api/actor.html``. A ``dirhtml`` build has the same
    ``format`` but writes ``api/actor/index.html``, so the links in the index
    would not fit the pages next to it.
    """
    target = Path(outdir) / INDEX_NAME
    target.write_text(
        json.dumps(collect(outdir, pages), ensure_ascii=False, indent=0) + "\n",
        encoding="utf-8",
    )
    return target


def problems(outdir) -> list[str]:
    """Return why the index next to the built pages is unusable, or an empty list.

    ``invoke docs.check`` runs this after the build: it fails when the hook did
    not write the file, when it is not JSON, when it does not match the pages
    that were just built (stale, truncated or from another builder) or when the
    entries the editor needs are missing.
    """
    root = Path(outdir)
    target = root / INDEX_NAME
    if not target.exists():
        return [f"Missing anchor index: {target}"]
    try:
        written = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"{target} is not readable JSON: {error}"]
    if not isinstance(written, dict):
        return [f"{target} does not hold an object of anchors"]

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
            f"{target} points to another page for {len(changed)} entry/entries, "
            f"e.g. {changed[0]!r}"
        )
    absent = [anchor for anchor in REQUIRED_ANCHORS if anchor not in written]
    if absent:
        problems.append(f"{target} lacks {absent[0]!r} (and {len(absent) - 1} more)")
    return problems
