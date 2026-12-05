import os

import pytest
pygame = pytest.importorskip("pygame")
from miniworlds.appearances.managers.image_manager import ImageManager

class DummyParent:
    def __init__(self, size):
        self.size = size
        self.width = size[0]
        self.height = size[1]

class DummyAppearance:
    LOAD_NEW_IMAGE = 2
    RELOAD_ACTUAL_IMAGE = 1
    def __init__(self, parent):
        self.parent = parent
        self.fill_color = (255, 0, 255, 255)
        self.is_scaled = False
        self._dirty = 0
    def set_dirty(self, *args, **kwargs):
        # emulate Appearance.set_dirty behavior minimal
        self._dirty = kwargs.get('status', args[1] if len(args) > 1 else 1)
        return None


def test_add_image_from_path_keeps_original_source_size(tmp_path):
    pygame.init()
    surf = pygame.Surface((64, 64))
    surf.fill((0, 255, 0))
    file = tmp_path / "test_img.png"
    pygame.image.save(surf, str(file))

    parent = DummyParent((32, 32))
    app = DummyAppearance(parent)
    im = ImageManager(app)
    idx = im.add_image_from_path(str(file))
    entry = im.images_list[idx]

    assert entry["type"] == ImageManager.IMAGE
    assert entry["source"] == str(file)
    assert entry["image"].get_size() == (64, 64)


def _write_png(path, size=(2, 2)):
    surf = pygame.Surface(size)
    surf.fill((255, 0, 0))
    pygame.image.save(surf, str(path))
    return str(path).replace("/", os.sep)


def test_image_cache_is_bounded_and_evicts_least_recently_used(tmp_path):
    pygame.init()
    ImageManager.clear_cache()
    old_max = ImageManager.MAX_CACHE_SIZE
    ImageManager.MAX_CACHE_SIZE = 3
    try:
        paths = [_write_png(tmp_path / f"img_{i}.png") for i in range(5)]
        for path in paths:
            ImageManager.load_image(path)
        assert len(ImageManager._images_dict) == 3
        # the two oldest entries were evicted
        assert list(ImageManager._images_dict) == paths[2:]
        # a cache hit moves the entry to the end (most recently used)
        ImageManager.load_image(paths[2])
        assert list(ImageManager._images_dict) == [paths[3], paths[4], paths[2]]
    finally:
        ImageManager.MAX_CACHE_SIZE = old_max
        ImageManager.clear_cache()


def test_app_reset_clears_image_cache(tmp_path):
    from miniworlds import App

    pygame.init()
    ImageManager.clear_cache()
    ImageManager.load_image(_write_png(tmp_path / "img.png"))
    assert ImageManager._images_dict

    App.reset(unittest=True, file=__file__)

    assert not ImageManager._images_dict


def test_image_cache_respects_the_byte_budget(tmp_path):
    pygame.init()
    ImageManager.clear_cache()
    old_bytes = ImageManager.MAX_CACHE_BYTES
    old_size = ImageManager.MAX_CACHE_SIZE
    ImageManager.MAX_CACHE_BYTES = 40 * 1024  # ~2 surfaces of 64x64
    ImageManager.MAX_CACHE_SIZE = 100
    try:
        paths = [_write_png(tmp_path / f"big_{i}.png", size=(64, 64)) for i in range(4)]
        for path in paths:
            ImageManager.load_image(path)
        assert ImageManager._cache_bytes <= ImageManager.MAX_CACHE_BYTES
        assert len(ImageManager._images_dict) < len(paths)
        assert list(ImageManager._images_dict) == paths[-len(ImageManager._images_dict):]
    finally:
        ImageManager.MAX_CACHE_BYTES = old_bytes
        ImageManager.MAX_CACHE_SIZE = old_size
        ImageManager.clear_cache()

    assert ImageManager._cache_bytes == 0
