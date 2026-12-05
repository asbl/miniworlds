"""The anchor index that tells the browser editor where a class or member is documented."""
import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[3] / "docs" / "source" / "_ext" / "api_anchors.py"

spec = importlib.util.spec_from_file_location("api_anchors", MODULE_PATH)
api_anchors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api_anchors)


def page(outdir: Path, name: str, body: str) -> Path:
    target = outdir / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"<html><body>{body}</body></html>", encoding="utf-8")
    return target


@pytest.mark.unit
class TestApiAnchors:
    def test_collect_maps_object_ids_to_page_and_anchor(self, tmp_path):
        page(tmp_path, "api/actor.html", '<h2 id="miniworlds.actors.actor.Actor.add_costume">m</h2>')
        page(tmp_path, "api/world.html", '<h2 id="miniworlds.worlds.world.World.act">m</h2>')

        anchors = api_anchors.collect(tmp_path)

        assert anchors == {
            "miniworlds.actors.actor.Actor.add_costume": "api/actor.html#miniworlds.actors.actor.Actor.add_costume",
            "miniworlds.worlds.world.World.act": "api/world.html#miniworlds.worlds.world.World.act",
        }

    def test_page_headings_are_not_objects(self, tmp_path):
        page(tmp_path, "index.html", '<h1 id="miniworlds">miniworlds</h1>')

        assert api_anchors.collect(tmp_path) == {}

    def test_member_documented_twice_keeps_the_first_page(self, tmp_path):
        page(tmp_path, "api/actor.html", '<p id="miniworlds.actors.actor.Actor.move">a</p>')
        page(tmp_path, "api/print.html", '<p id="miniworlds.actors.actor.Actor.move">b</p>')

        anchors = api_anchors.collect(tmp_path)

        assert anchors["miniworlds.actors.actor.Actor.move"] == "api/actor.html#miniworlds.actors.actor.Actor.move"

    def test_write_puts_the_index_next_to_the_pages(self, tmp_path):
        page(tmp_path, "api/actor.html", '<p id="miniworlds.actors.actor.Actor.act">a</p>')

        target = api_anchors.write(tmp_path)

        assert target == tmp_path / "api_anchors.json"
        written = json.loads(target.read_text(encoding="utf-8"))
        assert written["miniworlds.actors.actor.Actor.act"].startswith("api/actor.html#")
