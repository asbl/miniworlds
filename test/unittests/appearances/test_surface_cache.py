import pytest

pygame = pytest.importorskip("pygame")

from miniworlds.appearances.managers.surface_cache import SurfaceCache


def _scaled_source(size=(8, 8), color=(200, 30, 40, 255)):
    surface = pygame.Surface(size, pygame.SRCALPHA)
    surface.fill(color)
    return surface


def test_content_equal_surfaces_share_a_cache_entry():
    pygame.init()
    cache = SurfaceCache(max_bytes=1024 * 1024)
    first = _scaled_source()
    second = _scaled_source()
    render = lambda: pygame.transform.scale(first, (16, 16))

    with pytest.MonkeyPatch.context() as monkeypatch:
        calls = []
        original = pygame.transform.scale

        def counting_scale(image, size):
            calls.append(size)
            return original(image, size)

        monkeypatch.setattr(pygame.transform, "scale", counting_scale)
        cache.transform("scale", first, (16, 16), render)
        cache.transform("scale", second, (16, 16), render)

    # Identical pixels in a different surface object are one cache entry.
    assert len(calls) == 1


def test_pixel_change_invalidates_the_cache_entry():
    pygame.init()
    cache = SurfaceCache(max_bytes=1024 * 1024)
    source = _scaled_source()
    render = lambda: pygame.transform.scale(source, (16, 16))

    first = cache.transform("scale", source, (16, 16), render)
    assert first.get_at((0, 0))[:3] == (200, 30, 40)

    source.fill((10, 200, 40, 255))
    second = cache.transform("scale", source, (16, 16), render)
    assert second.get_at((0, 0))[:3] == (10, 200, 40)


def test_pixel_formats_never_share_a_cache_key():
    pygame.init()
    rgba = pygame.Surface((4, 4), pygame.SRCALPHA)
    rgba.fill((10, 20, 30, 255))
    bgra = pygame.Surface((4, 4), 0, 32, (0x000000FF, 0x0000FF00, 0x00FF0000, 0xFF000000))
    bgra.fill((10, 20, 30, 255))

    assert SurfaceCache._image_key(rgba) != SurfaceCache._image_key(bgra)


def test_indexed_palettes_never_share_a_cache_key():
    pygame.init()
    red = pygame.Surface((4, 4), depth=8)
    red.fill(1)
    red_palette = [(0, 0, 0)] * 256
    red_palette[1] = (255, 0, 0)
    red.set_palette(red_palette)

    green = pygame.Surface((4, 4), depth=8)
    green.fill(1)
    green_palette = [(0, 0, 0)] * 256
    green_palette[1] = (0, 255, 0)
    green.set_palette(green_palette)

    # Same index bytes, different palette colors: distinct entries.
    assert SurfaceCache._image_key(red) != SurfaceCache._image_key(green)
