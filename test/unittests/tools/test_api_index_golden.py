"""Golden snapshot of the editor-facing ``api_index`` output.

``build_index()`` feeds autocomplete and the API reference in
miniworlds-editor. This test pins the whole catalog so a change to the
public API surface is a deliberate, reviewable diff: regenerate the golden
file with ``MINIWORLDS_UPDATE_GOLDEN=1`` and commit it together with the
change.
"""
import json
import os
from pathlib import Path

from miniworlds.tools.api_index import build_index

GOLDEN_PATH = Path(__file__).parent / "golden" / "api_index.json"


def test_api_index_matches_golden_snapshot():
    index = build_index()
    if os.environ.get("MINIWORLDS_UPDATE_GOLDEN"):
        GOLDEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_PATH.write_text(
            json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    assert GOLDEN_PATH.exists(), (
        "golden snapshot missing; regenerate with MINIWORLDS_UPDATE_GOLDEN=1"
    )
    assert index == json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
