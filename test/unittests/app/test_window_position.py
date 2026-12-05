from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pygame

from miniworlds.base.window import Window


class TestWindowPosition(unittest.TestCase):
    def test_window_position_centers_when_window_fits_screen(self):
        window = Window.__new__(Window)
        window.app = SimpleNamespace(
            platform=SimpleNamespace(
                display_info=Mock(return_value=SimpleNamespace(current_w=1000, current_h=800))
            )
        )

        self.assertEqual(window._window_position_within_screen(400, 300), (300, 250))

    def test_window_position_uses_top_left_when_window_is_larger_than_screen(self):
        window = Window.__new__(Window)
        window.app = SimpleNamespace(
            platform=SimpleNamespace(
                display_info=Mock(return_value=SimpleNamespace(current_w=1000, current_h=800))
            )
        )

        self.assertEqual(window._window_position_within_screen(1200, 900), (0, 0))

    def test_initial_placeholder_uses_real_window_position(self):
        surface = Mock()
        platform = SimpleNamespace(
            display_info=Mock(return_value=SimpleNamespace(current_w=1000, current_h=800)),
            set_mode=Mock(return_value=surface),
            set_window_position=Mock(),
            is_web=Mock(return_value=False),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=False, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = False
        window._fit_desktop = False
        window._replit = False
        window.mode = False

        with patch.dict(os.environ, {}, clear=False):
            window._update_surface()
            self.assertEqual(os.environ["SDL_VIDEO_WINDOW_POS"], "300,250")

        platform.set_mode.assert_called_once_with((1, 1))
        platform.set_window_position.assert_called_once_with((300, 250))
        surface.set_alpha.assert_called_once_with(None)

    def test_web_ignores_desktop_window_modes(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=True),
            set_mode=Mock(return_value=surface),
            toggle_fullscreen=Mock(),
            get_window_inner_size=Mock(return_value=(1024, 768)),
            set_canvas_css_size=Mock(),
            install_resize_handler=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = True
        window._fit_desktop = True
        window._replit = True
        window.mode = False

        window._update_surface()

        platform.set_mode.assert_called_once_with((400, 300))
        platform.toggle_fullscreen.assert_not_called()
        # fullscreen wins and stretches the canvas element to the window size
        platform.set_canvas_css_size.assert_called_once_with(1024, 768)
        surface.set_alpha.assert_called_once_with(None)

    def test_web_fit_desktop_scales_canvas_preserving_aspect_ratio(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=True),
            set_mode=Mock(return_value=surface),
            get_window_inner_size=Mock(return_value=(1000, 800)),
            set_canvas_css_size=Mock(),
            install_resize_handler=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = False
        window._fit_desktop = True
        window._replit = False
        window.mode = False

        window._update_surface()

        # scale = min(1000/400, 800/300) = 2.5 -> 1000x750
        platform.set_canvas_css_size.assert_called_once_with(1000, 750)

    def test_web_replit_scales_canvas_to_800x600_clamped_to_window(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=True),
            set_mode=Mock(return_value=surface),
            get_window_inner_size=Mock(return_value=(500, 1000)),
            set_canvas_css_size=Mock(),
            install_resize_handler=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = False
        window._fit_desktop = False
        window._replit = True
        window.mode = False

        window._update_surface()

        platform.set_canvas_css_size.assert_called_once_with(500, 600)

    def test_web_without_window_mode_resets_canvas_css_size(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=True),
            set_mode=Mock(return_value=surface),
            get_window_inner_size=Mock(return_value=(1024, 768)),
            set_canvas_css_size=Mock(),
            install_resize_handler=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = False
        window._fit_desktop = False
        window._replit = False
        window.mode = False

        window._update_surface()

        platform.set_canvas_css_size.assert_called_once_with(None, None)

    def test_web_fullscreen_without_dom_leaves_canvas_untouched(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=True),
            set_mode=Mock(return_value=surface),
            get_window_inner_size=Mock(return_value=(0, 0)),
            set_canvas_css_size=Mock(),
            install_resize_handler=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = True
        window._fit_desktop = False
        window._replit = False
        window.mode = False

        window._update_surface()

        # e.g. inside a web worker without DOM access: reset (a no-op there)
        platform.set_canvas_css_size.assert_called_once_with(None, None)

    def test_desktop_fullscreen_keeps_scaled_mode(self):
        surface = Mock()
        platform = SimpleNamespace(
            is_web=Mock(return_value=False),
            set_mode=Mock(return_value=surface),
            toggle_fullscreen=Mock(),
        )
        window = Window.__new__(Window)
        window.app = SimpleNamespace(init=True, platform=platform)
        window.worlds_manager = SimpleNamespace(worlds_total_width=400, worlds_total_height=300)
        window._fullscreen = True
        window._fit_desktop = False
        window._replit = False
        window.mode = False

        window._update_surface()

        platform.set_mode.assert_called_once_with((400, 300), pygame.SCALED)
        platform.toggle_fullscreen.assert_called_once_with()
        surface.set_alpha.assert_called_once_with(None)


if __name__ == "__main__":
    unittest.main()
