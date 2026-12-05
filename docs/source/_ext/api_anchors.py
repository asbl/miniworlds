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
"""
import json
import re
from pathlib import Path

INDEX_NAME = "api_anchors.json"

# Autodoc anchors are the dotted object path, e.g. ``miniworlds.worlds.world.World.act``.
# Page headings use plain slugs, so anchoring on a dot keeps them out.
_ANCHOR_ID = re.compile(r'id="(miniworlds\.[\w.]*)"')


def collect(outdir) -> dict:
    """Map every documented engine anchor to ``<page>#<anchor>`` below ``outdir``.

    A member documented on two pages keeps the first page in build order, so the
    file stays deterministic between builds.
    """
    root = Path(outdir)
    anchors: dict[str, str] = {}
    for page in sorted(root.rglob("*.html")):
        for anchor in _ANCHOR_ID.findall(page.read_text(encoding="utf-8", errors="ignore")):
            anchors.setdefault(anchor, f"{page.relative_to(root).as_posix()}#{anchor}")
    return dict(sorted(anchors.items()))


def write(outdir) -> Path:
    """Write the anchor index and return its path."""
    target = Path(outdir) / INDEX_NAME
    target.write_text(
        json.dumps(collect(outdir), ensure_ascii=False, indent=0) + "\n",
        encoding="utf-8",
    )
    return target
