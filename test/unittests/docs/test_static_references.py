"""The media check that keeps ``_static`` links of the built pages alive."""
from pathlib import Path

import pytest

import tasks


def page(language_root: Path, name: str, body: str) -> Path:
    target = language_root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"<html><body>{body}</body></html>", encoding="utf-8")
    return target


def static_file(language_root: Path, name: str) -> Path:
    target = language_root / "_static" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"media")
    return target


def language_roots(tmp_path: Path) -> list[Path]:
    roots = [tmp_path / language for language in ("de", "en")]
    for root in roots:
        root.mkdir()
    return roots


@pytest.mark.unit
class TestStaticReferences:
    def test_existing_file_is_not_reported(self, tmp_path):
        for language_root in language_roots(tmp_path):
            static_file(language_root, "jump.png")
            page(language_root, "api/actor.html", '<img src="../_static/jump.png">')

        assert tasks._static_reference_problems(tmp_path) == []

    def test_wrong_depth_is_reported_for_both_languages(self, tmp_path):
        for language_root in language_roots(tmp_path):
            static_file(language_root, "jump.webm")
            page(
                language_root,
                "libraries/physics/actor_physics.html",
                '<source src="../_static/jump.webm" type="video/webm">',
            )

        problems = tasks._static_reference_problems(tmp_path)

        assert len(problems) == 2
        assert all("libraries/physics/actor_physics.html" in problem for problem in problems)
        assert all("missing file referenced as '../_static/jump.webm'" in problem for problem in problems)

    def test_absolute_urls_theme_macros_and_source_listings_are_ignored(self, tmp_path):
        for language_root in language_roots(tmp_path):
            page(
                language_root,
                "index.html",
                '<img src="/_static/logo.png">'
                '<img src="https://example.org/_static/logo.png">',
            )
            page(language_root, "_static/webpack-macros.html", 'href="{{ pathto(\'_static/theme.css\', 1) }}"')
            page(language_root, "_modules/module.html", 'src="../_static/lost.png"')

        assert tasks._static_reference_problems(tmp_path) == []

    def test_missing_language_build_is_reported(self, tmp_path):
        (tmp_path / "de").mkdir()

        problems = tasks._static_reference_problems(tmp_path)

        assert problems == [f"Missing build output: {tmp_path / 'en'}"]
