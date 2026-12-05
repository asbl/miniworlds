"""The topic index that tells the browser editor where an error message is explained."""
import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[3] / "docs" / "source" / "_ext" / "help_topics.py"

spec = importlib.util.spec_from_file_location("help_topics", MODULE_PATH)
help_topics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(help_topics)


def page(outdir: Path, name: str, body: str) -> Path:
    target = outdir / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"<html><body>{body}</body></html>", encoding="utf-8")
    return target


def all_topics(outdir: Path) -> None:
    """A page that carries every anchor the editor names."""
    page(outdir, "tutorial/errors.html", "".join(f'<section id="{topic}"></section>' for topic in help_topics.REQUIRED_TOPICS))


@pytest.mark.unit
class TestHelpTopics:
    def test_collect_maps_a_topic_to_page_and_anchor(self, tmp_path):
        page(tmp_path, "tutorial/errors.html", '<section id="error-name"></section>')
        assert help_topics.collect(tmp_path) == {"error-name": "tutorial/errors.html#error-name"}

    def test_collect_ignores_other_ids(self, tmp_path):
        page(tmp_path, "tutorial/errors.html", '<h2 id="a-word-is-not-known">x</h2><section id="error-name"></section>')
        page(tmp_path, "api/actor.html", '<h2 id="miniworlds.actors.actor.Actor">x</h2>')
        assert list(help_topics.collect(tmp_path)) == ["error-name"]

    def test_collect_keeps_the_first_page_in_build_order(self, tmp_path):
        page(tmp_path, "b.html", '<section id="error-name"></section>')
        page(tmp_path, "a.html", '<section id="error-name"></section>')
        assert help_topics.collect(tmp_path)["error-name"] == "a.html#error-name"

    def test_write_names_the_file_the_check_expects(self, tmp_path):
        page(tmp_path, "tutorial/errors.html", '<section id="error-name"></section>')
        target = help_topics.write(tmp_path)
        assert target.name == "help_topics.json"
        assert json.loads(target.read_text(encoding="utf-8")) == {"error-name": "tutorial/errors.html#error-name"}

    def test_write_ignores_html_left_by_a_deleted_source_document(self, tmp_path):
        page(tmp_path, "tutorial/errors.html", '<section id="error-name"></section>')
        page(tmp_path, "tutorial/removed.html", '<section id="error-old"></section>')

        target = help_topics.write(tmp_path, ["tutorial/errors.html"])

        assert json.loads(target.read_text(encoding="utf-8")) == {"error-name": "tutorial/errors.html#error-name"}

    def test_a_missing_index_is_a_problem(self, tmp_path):
        all_topics(tmp_path)
        assert "Missing help topic index" in help_topics.problems(tmp_path)[0]

    def test_a_stale_index_is_a_problem(self, tmp_path):
        all_topics(tmp_path)
        help_topics.write(tmp_path)
        page(tmp_path, "tutorial/errors.html", '<section id="error-name"></section>')
        assert "out of date" in " ".join(help_topics.problems(tmp_path))

    def test_a_topic_pointing_elsewhere_is_a_problem(self, tmp_path):
        all_topics(tmp_path)
        help_topics.write(tmp_path)
        target = tmp_path / "help_topics.json"
        written = json.loads(target.read_text(encoding="utf-8"))
        written["error-name"] = "tutorial/other.html#error-name"
        target.write_text(json.dumps(written), encoding="utf-8")
        assert "points to another page" in " ".join(help_topics.problems(tmp_path))

    def test_a_topic_the_editor_names_must_be_documented(self, tmp_path):
        page(tmp_path, "tutorial/errors.html", '<section id="error-name"></section>')
        help_topics.write(tmp_path)
        problems = " ".join(help_topics.problems(tmp_path))
        assert "lacks 'error-assert'" in problems  # the first one missing, alphabetically

    def test_a_broken_index_is_a_problem(self, tmp_path):
        all_topics(tmp_path)
        (tmp_path / "help_topics.json").write_text("{nope", encoding="utf-8")
        assert "not readable JSON" in " ".join(help_topics.problems(tmp_path))

    def test_the_required_topics_are_the_sections_of_the_error_page(self):
        # the editor maps an exception to one of these names; a typo here would
        # silently cost the hint its link, so the list is spelled out
        assert len(help_topics.REQUIRED_TOPICS) == 16
        assert set(help_topics.REQUIRED_TOPICS) == {
            "error-assert", "error-attribute", "error-file", "error-import",
            "error-indent", "error-index", "error-input", "error-key",
            "error-name", "error-number", "error-recursion", "error-self",
            "error-syntax", "error-type", "error-value", "error-zero",
        }
