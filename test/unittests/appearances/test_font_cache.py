import sys
import warnings
from unittest.mock import patch

import pygame

from miniworlds.appearances.managers.font_manager import FontManager


def test_font_reused_for_measurement_and_invalidated_on_changes():
    pygame.font.init()
    manager = FontManager(None)
    manager.font_size = 14
    with patch('pygame.font.SysFont', wraps=pygame.font.SysFont) as factory:
        font = manager.font
        manager.get_text_width('score')
        manager.get_text_height()
        assert manager.font is font
        assert factory.call_count == 1
        manager.font_size = 20
        assert manager.font is not font
        manager.font_style = 'serif'
        manager.font
        assert factory.call_count == 3
    previous = manager.font
    pygame.font.quit()
    pygame.font.init()
    assert manager.font is not previous
    previous = manager.font
    pygame.font.quit()
    assert manager.font is not previous
    assert pygame.font.get_init()


def test_no_missing_font_warning_on_platforms_without_system_fonts():
    """Pyodide (emscripten) has no system fonts; the fallback must stay quiet."""
    pygame.font.init()
    sysfont = pygame.sysfont
    saved = (sysfont.is_init, dict(sysfont.Sysfonts), dict(sysfont.Sysalias))
    try:
        with patch.object(sys, "platform", "emscripten"), patch.object(sysfont, "is_init", False):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                manager = FontManager(None)
                manager.font_size = 16
                assert manager.font.get_height() > 0
                assert not [w for w in caught if "font" in str(w.message).lower()]
    finally:
        sysfont.is_init = saved[0]
        sysfont.Sysfonts.clear()
        sysfont.Sysfonts.update(saved[1])
        sysfont.Sysalias.clear()
        sysfont.Sysalias.update(saved[2])
