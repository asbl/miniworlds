import asyncio
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pygame

from miniworlds.base.platform import PlatformAdapter


class TestPlatformAdapter(unittest.TestCase):
    def test_ensure_audio_prefers_dummy_backend_in_test_mode(self):
        adapter = PlatformAdapter()

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SDL_AUDIODRIVER", None)
            os.environ["MINIWORLDS_TEST_FAST"] = "1"
            with patch("pygame.mixer.init") as init_mock:
                adapter.ensure_audio()

                self.assertEqual(os.environ["SDL_AUDIODRIVER"], "dummy")
                init_mock.assert_called_once_with()

    def test_ensure_audio_falls_back_to_dummy_backend_after_init_error(self):
        adapter = PlatformAdapter()

        with patch.dict(os.environ, {}, clear=True):
            with patch("pygame.mixer.init", side_effect=[pygame.error("boom"), None]) as init_mock:
                with patch("pygame.mixer.quit") as quit_mock:
                    adapter.ensure_audio()

                    self.assertEqual(os.environ["SDL_AUDIODRIVER"], "dummy")
                    self.assertEqual(init_mock.call_count, 2)
                    quit_mock.assert_called_once_with()

    def test_get_package_version_returns_unknown_for_missing_distribution(self):
        adapter = PlatformAdapter()

        self.assertEqual(
            adapter.get_package_version("__missing_miniworlds_test_package__"),
            "unknown",
        )

    def test_get_package_version_returns_unknown_without_importlib_metadata(self):
        adapter = PlatformAdapter()

        with patch.dict("sys.modules", {"importlib.metadata": None}):
            self.assertEqual(adapter.get_package_version("miniworlds"), "unknown")


class TestPlatformFramePacing(unittest.TestCase):
    def _make_web_adapter(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: True
        return adapter

    def test_wait_for_frame_desktop_sleeps_wait_time(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        with patch("miniworlds.base.platform.asyncio.sleep", new=AsyncMock()) as sleep_mock:
            asyncio.run(adapter.wait_for_frame(0.02))
            sleep_mock.assert_awaited_once_with(0.02)

    def test_wait_for_frame_web_awaits_one_animation_frame_without_wait(self):
        adapter = self._make_web_adapter()

        with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
            asyncio.run(adapter.wait_for_frame(0))

        self.assertEqual(raf_mock.await_count, 1)
        self.assertTrue(adapter._frame_yielded)

    def test_wait_for_frame_web_awaits_animation_frames_until_deadline(self):
        adapter = self._make_web_adapter()

        # 30 fps budget at a 60 Hz display: two rAF ticks (16.6 ms apart).
        with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
            with patch("miniworlds.base.platform.time.perf_counter", side_effect=[0.0, 0.0166, 0.0333]):
                asyncio.run(adapter.wait_for_frame(0.033))

        self.assertEqual(raf_mock.await_count, 2)
        self.assertTrue(adapter._frame_yielded)

    def test_wait_for_frame_web_full_60fps_budget_takes_one_tick(self):
        adapter = self._make_web_adapter()

        # A full 60 fps budget (16.6 ms) must not pay a second rAF tick when
        # the first one lands fractionally before the deadline.
        with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
            with patch("miniworlds.base.platform.time.perf_counter", side_effect=[0.0, 0.0162]):
                asyncio.run(adapter.wait_for_frame(1 / 60))

        self.assertEqual(raf_mock.await_count, 1)
        self.assertTrue(adapter._frame_yielded)

    def test_wait_for_frame_web_falls_back_to_sleep_without_raf(self):
        adapter = self._make_web_adapter()
        adapter._raf_unavailable = True

        with patch("miniworlds.base.platform.asyncio.sleep", new=AsyncMock()) as sleep_mock:
            asyncio.run(adapter.wait_for_frame(0.016))

        sleep_mock.assert_awaited_once_with(0.016)
        self.assertTrue(adapter._frame_yielded)

    def test_wait_for_frame_skip_delay_does_not_mark_frame_yielded(self):
        adapter = self._make_web_adapter()

        with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
            asyncio.run(adapter.wait_for_frame(0.016, skip_delay=True))

        self.assertEqual(raf_mock.await_count, 0)
        self.assertFalse(adapter._frame_yielded)

    def test_yield_mainloop_skips_extra_hop_after_wait_for_frame(self):
        adapter = self._make_web_adapter()

        async def scenario():
            with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
                await adapter.wait_for_frame(0)
                await adapter.yield_mainloop()
                return raf_mock.await_count

        self.assertEqual(asyncio.run(scenario()), 1)
        self.assertFalse(adapter._frame_yielded)

    def test_yield_mainloop_uses_animation_frame_when_no_wait_happened(self):
        adapter = self._make_web_adapter()

        with patch.object(adapter, "_await_animation_frame", new=AsyncMock(return_value=True)) as raf_mock:
            asyncio.run(adapter.yield_mainloop())

        self.assertEqual(raf_mock.await_count, 1)

    def test_yield_mainloop_desktop_unchanged(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        with patch("miniworlds.base.platform.asyncio.sleep", new=AsyncMock()) as sleep_mock:
            asyncio.run(adapter.yield_mainloop())

        sleep_mock.assert_awaited_once_with(0)

    def test_set_video_driver_reinitialises_display_with_driver(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        with patch.dict(os.environ, {}, clear=False), \
                patch("miniworlds.base.platform.pygame.display") as display:
            display.get_init.return_value = True
            display.get_driver.return_value = "wayland"
            adapter.set_video_driver(" X11 ")

            self.assertEqual(os.environ["SDL_VIDEODRIVER"], "x11")
        display.quit.assert_called_once_with()
        display.init.assert_called_once_with()

    def test_set_video_driver_keeps_display_if_driver_already_active(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        with patch("miniworlds.base.platform.pygame.display") as display:
            display.get_init.return_value = True
            display.get_driver.return_value = "x11"
            adapter.set_video_driver("x11")

        display.quit.assert_not_called()

    def test_set_video_driver_restores_previous_driver_if_unavailable(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "wayland"}), \
                patch("miniworlds.base.platform.pygame.display") as display:
            display.get_init.return_value = True
            display.get_driver.return_value = "wayland"
            display.init.side_effect = [pygame.error("x11 not available"), None]
            with self.assertRaises(RuntimeError) as context:
                adapter.set_video_driver("x11")

            self.assertEqual(os.environ["SDL_VIDEODRIVER"], "wayland")
        self.assertIn("x11", str(context.exception))
        self.assertEqual(display.init.call_count, 2)

    def test_set_video_driver_is_ignored_in_the_browser(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: True

        with patch("miniworlds.base.platform.pygame.display") as display:
            adapter.set_video_driver("x11")

        display.quit.assert_not_called()


class TestPlatformResizeHandler(unittest.TestCase):
    def test_resize_handler_is_noop_on_desktop(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False

        adapter.install_resize_handler(lambda: None)

        self.assertIsNone(adapter._resize_proxy)

    def test_resize_handler_registers_and_removes_in_browser(self):
        listeners = {}
        window = SimpleNamespace(
            addEventListener=lambda name, proxy: listeners.setdefault(name, proxy),
            removeEventListener=lambda name, proxy: listeners.pop(name, None),
        )
        fake_js = SimpleNamespace(window=window)
        fake_ffi = SimpleNamespace(create_proxy=lambda function: function)
        adapter = PlatformAdapter()
        adapter.is_web = lambda: True
        calls = []

        with patch.dict(sys.modules, {"pyodide": SimpleNamespace(), "pyodide.ffi": fake_ffi, "js": fake_js}):
            adapter.install_resize_handler(lambda: calls.append(1))
            self.assertIn("resize", listeners)
            listeners["resize"](None)
            self.assertEqual(calls, [1])

            adapter.remove_resize_handler()

        self.assertNotIn("resize", listeners)
        self.assertIsNone(adapter._resize_proxy)


class TestPlatformCanvasScaling(unittest.TestCase):
    def _make_web_adapter(self, js_module):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: True
        return adapter, js_module

    @staticmethod
    def _fake_js(inner_size=(1280, 720), with_module_canvas=False):
        canvas = SimpleNamespace(style=SimpleNamespace(width="", height=""))
        document = SimpleNamespace(
            getElementById=lambda element_id: canvas if element_id == "canvas" else None,
            querySelector=lambda selector: canvas if selector == "canvas" else None,
        )
        module_canvas = None
        if with_module_canvas:
            module_canvas = SimpleNamespace(style=SimpleNamespace(width="", height=""))
        module = SimpleNamespace(canvas=module_canvas) if with_module_canvas else None
        window = SimpleNamespace(innerWidth=inner_size[0], innerHeight=inner_size[1])
        return SimpleNamespace(window=window, document=document, Module=module), canvas

    def test_canvas_css_size_is_noop_on_desktop(self):
        adapter = PlatformAdapter()
        adapter.is_web = lambda: False
        fake_js, canvas = self._fake_js()

        with patch.dict(sys.modules, {"js": fake_js}):
            adapter.set_canvas_css_size(800, 600)
            self.assertEqual(adapter.get_window_inner_size(), (0, 0))

        self.assertEqual(canvas.style.width, "")
        self.assertEqual(canvas.style.height, "")

    def test_window_inner_size_reads_browser_window(self):
        fake_js, _ = self._fake_js(inner_size=(1024, 768))
        adapter, _ = self._make_web_adapter(fake_js)

        with patch.dict(sys.modules, {"js": fake_js}):
            self.assertEqual(adapter.get_window_inner_size(), (1024, 768))

    def test_window_inner_size_is_zero_without_dom(self):
        # e.g. inside a web worker: no window/document globals
        fake_js = SimpleNamespace()
        adapter, _ = self._make_web_adapter(fake_js)

        with patch.dict(sys.modules, {"js": fake_js}):
            self.assertEqual(adapter.get_window_inner_size(), (0, 0))
            adapter.set_canvas_css_size(800, 600)  # must not raise

    def test_set_canvas_css_size_sets_and_resets_style(self):
        fake_js, canvas = self._fake_js()
        adapter, _ = self._make_web_adapter(fake_js)

        with patch.dict(sys.modules, {"js": fake_js}):
            adapter.set_canvas_css_size(1024, 768)
            self.assertEqual(canvas.style.width, "1024px")
            self.assertEqual(canvas.style.height, "768px")

            adapter.set_canvas_css_size(None, None)
            self.assertEqual(canvas.style.width, "")
            self.assertEqual(canvas.style.height, "")

    def test_canvas_resolution_prefers_the_sdl_module_canvas(self):
        fake_js, page_canvas = self._fake_js(with_module_canvas=True)
        module_canvas = fake_js.Module.canvas
        adapter, _ = self._make_web_adapter(fake_js)

        with patch.dict(sys.modules, {"js": fake_js}):
            adapter.set_canvas_css_size(640, 480)

        self.assertEqual(module_canvas.style.width, "640px")
        self.assertEqual(page_canvas.style.width, "")


if __name__ == "__main__":
    unittest.main()
