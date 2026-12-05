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

    def test_write_ignores_html_left_by_a_deleted_source_document(self, tmp_path):
        page(tmp_path, "api/current.html", '<h2 id="miniworlds.Actor">Aktuell</h2>')
        page(tmp_path, "api/removed.html", '<h2 id="miniworlds.World">Veraltet</h2>')

        target = api_anchors.write(tmp_path, ["api/current.html"])

        assert json.loads(target.read_text(encoding="utf-8")) == {
            "miniworlds.Actor": "api/current.html#miniworlds.Actor",
        }


def engine_pages(outdir: Path) -> Path:
    """The pages the required anchors live on, as the engine build writes them."""
    ids = "".join(f'<p id="{anchor}">x</p>' for anchor in api_anchors.REQUIRED_ANCHORS[:2])
    page(outdir, "api/actor.html", ids)
    ids = "".join(f'<p id="{anchor}">x</p>' for anchor in api_anchors.REQUIRED_ANCHORS[2:])
    page(outdir, "api/world.html", ids)
    return outdir


@pytest.mark.unit
class TestAnchorIndexProblems:
    def test_a_fresh_index_next_to_its_pages_has_no_problems(self, tmp_path):
        api_anchors.write(engine_pages(tmp_path))

        assert api_anchors.problems(tmp_path) == []

    def test_a_missing_index_is_reported(self, tmp_path):
        engine_pages(tmp_path)

        assert api_anchors.problems(tmp_path) == [f"Missing anchor index: {tmp_path / 'api_anchors.json'}"]

    def test_a_file_that_is_not_json_is_reported(self, tmp_path):
        engine_pages(tmp_path)
        (tmp_path / "api_anchors.json").write_text("kein json", encoding="utf-8")

        problems = api_anchors.problems(tmp_path)

        assert len(problems) == 1 and "not readable JSON" in problems[0]

    def test_a_json_list_is_reported(self, tmp_path):
        engine_pages(tmp_path)
        (tmp_path / "api_anchors.json").write_text("[1, 2]", encoding="utf-8")

        assert api_anchors.problems(tmp_path) == [f"{tmp_path / 'api_anchors.json'} does not hold an object of anchors"]

    def test_an_index_from_another_build_is_out_of_date(self, tmp_path):
        api_anchors.write(engine_pages(tmp_path))
        page(tmp_path, "api/late.html", '<p id="miniworlds.actors.actor.Actor.remove">x</p>')

        problems = api_anchors.problems(tmp_path)

        assert len(problems) == 1 and "out of date" in problems[0] and "1 missing" in problems[0]

    def test_an_entry_that_points_elsewhere_is_reported(self, tmp_path):
        root = engine_pages(tmp_path)
        api_anchors.write(root)
        target = root / "api_anchors.json"
        written = json.loads(target.read_text(encoding="utf-8"))
        written["miniworlds.actors.actor.Actor"] = "api/world.html#miniworlds.actors.actor.Actor"
        target.write_text(json.dumps(written), encoding="utf-8")

        problems = api_anchors.problems(root)

        assert len(problems) == 1 and "points to another page" in problems[0]

    def test_an_index_without_the_engine_anchors_is_reported(self, tmp_path):
        page(tmp_path, "index.html", '<h1 id="nothing">leer</h1>')
        (tmp_path / "api_anchors.json").write_text("{}", encoding="utf-8")

        problems = api_anchors.problems(tmp_path)

        assert len(problems) == 1 and "lacks" in problems[0] and api_anchors.REQUIRED_ANCHORS[0] in problems[0]
