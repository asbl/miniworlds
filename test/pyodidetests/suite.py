"""Core miniworlds smoke tests executed inside Pyodide."""

from __future__ import annotations

import asyncio
import builtins
import importlib
import json
import math
from pathlib import Path
import sys
import traceback
import wave
from unittest.mock import patch

import pygame
import pymunk

from miniworlds import (
    ActionTimer,
    Actor,
    App,
    ActorPool,
    Circle,
    HexWorld,
    Input,
    LoopActionTimer,
    Rectangle,
    TiledWorld,
    Toolbar,
    World,
)
from miniworlds_physics import PhysicsWorld
from miniworlds.base.project_validator import IssueCode, ProjectValidator, Severity
from miniworlds.appearances.managers.font_manager import FontManager


def _reset() -> None:
    App.reset(unittest=True, file="/project/main.py")


def test_pixel_world_actor_and_costume() -> None:
    _reset()
    world = World(160, 120)
    actor = Actor((20, 30), world=world)
    actor.add_costume((255, 0, 0, 255))
    actor.size = (24, 18)
    actor.direction = 90
    actor.move(15)

    assert actor.position == (35, 30)
    assert actor.size == (24, 18)
    assert actor.costume is not None
    assert actor in world.actors


def test_collision_and_removal() -> None:
    _reset()
    world = World(160, 120)
    first = Rectangle((20, 20), 30, 30, world=world)
    second = Rectangle((35, 20), 30, 30, world=world)

    assert first.detect_actor_at() is second
    second.remove()
    assert second not in world.actors


def test_self_detection_and_moose_group_avoidance() -> None:
    _reset()
    world = World(240, 240)
    actor = Actor((20, 20), world=world)
    other = Actor((25, 20), world=world)
    for candidate in (actor, other):
        candidate.size = (24, 24)
        candidate.add_costume((255, 0, 0))
    for collision_type in ("rect", "static-rect", "circle", "mask"):
        actor.collision_type = collision_type
        other.collision_type = collision_type
        assert actor.detect(actor) is None
        assert actor.detect(filter=actor) is None
        assert actor.detect_all(actor) == []
        assert actor.detect(other) is other
    actor.remove()
    other.remove()

    enemies = [Actor(position, world=world) for position in ((40, 40), (150, 40), (40, 150))]
    for enemy in enemies:
        enemy.size = (24, 24)
        enemy.collision_type = "rect"
    initial = [enemy.position for enemy in enemies]
    for enemy in enemies:
        enemy.move_towards((180, 180), 11)
        for first in enemies:
            for second in enemies:
                assert first.detect(second) is None
    for position, enemy in zip(initial, enemies):
        assert math.isclose(math.dist(position, enemy.position), 11)


def test_tiled_world_movement_and_detection() -> None:
    _reset()
    world = TiledWorld(6, 5)
    player = Actor((1, 2), world=world)
    target = Actor((3, 2), world=world)
    player.direction = 90
    player.move(distance=2)

    assert player.position == (3, 2)
    assert target in world.detect_actors((3, 2))
    player.undo_move()
    assert player.position == (1, 2)


def test_blockable_grid_movement_uses_world_coordinates() -> None:
    for world_class in (TiledWorld, HexWorld):
        _reset()
        world = world_class(5, 5, tile_size=40)
        origin_wall = Actor((0, 0), world=world)
        origin_wall.is_blocking = True
        wall = Actor((2, 1), world=world)
        wall.is_blocking = True
        player = Actor((1, 1), world=world)
        player.is_blockable = True
        assert wall in player.detect_actors_at(direction=90, distance=1)
        player.move_in_direction("right")
        assert player.position == (1, 1)
        wall.remove()
        player.move_in_direction("right")
        assert player.position == (2, 1)


def test_hex_costumes_and_neighbor_picking() -> None:
    _reset()
    world = HexWorld(7, 7, tile_size=40)
    field = Actor((4, 3), world=world)
    field.fill_color = (220, 180, 60)
    field.border = 1
    player = Actor((3, 3), world=world)
    player.fill_color = (60, 130, 220)
    for actor in (field, player):
        image = actor.costume.get_image()
        assert image.get_at((0, 0)).a == 0
        assert tuple(image.get_at(image.get_rect().center))[:3] == actor.fill_color
    neighbors = [tile.position for tile in world.get_tiles_in_ring(player.position, 1)]
    assert len(neighbors) == 6
    assert player.position not in neighbors
    picked = world.get_tile_from_pixel(world.to_pixel(field.position))
    assert picked.position in neighbors
    player.position = picked.position
    assert player.position == field.position


def test_uploaded_project_supports_local_modules_and_data_files() -> None:
    _reset()
    sys.modules.pop("student_helper", None)
    helper = importlib.import_module("student_helper")
    levels = json.loads(Path("data/levels.json").read_text(encoding="utf-8"))

    assert Path.cwd() == Path("/project")
    assert helper.START_POSITION == (24, 36)
    assert helper.move_distance() == 12
    assert levels["start"] == "school-yard"
    assert levels["levels"][-1] == "library"


def test_nested_package_and_unicode_text_survive_upload() -> None:
    _reset()
    sys.modules.pop("game", None)
    game = importlib.import_module("game")
    dialog = Path("data/dialog_de.txt").read_text(encoding="utf-8").strip()

    assert game.PLAYER_NAME == "Ada"
    assert dialog == "Willkommen in der Schüler-Welt!"


def test_relative_image_paths_and_extension_lookup() -> None:
    _reset()
    world = World(160, 120)
    explicit = Actor((10, 10), world=world)
    extensionless = Actor((40, 10), world=world)
    leading_slash = Actor((70, 10), world=world)

    explicit.add_costume("images/player.png")
    extensionless.add_costume("player")
    leading_slash.add_costume("/images/player.png")

    assert explicit.costume.get_image().get_size() == (40, 40)
    assert extensionless.costume.get_image().get_size() == (40, 40)
    assert leading_slash.costume.get_image().get_size() == (40, 40)


def test_multiple_uploaded_images_can_be_switched_and_animated() -> None:
    _reset()
    world = World(160, 120)
    actor = Actor((10, 10), world=world)
    costume = actor.add_costume(["images/player.png", "images/ball.png"])

    assert len(costume.image_manager.images_list) == 2
    assert costume.set_image(1)
    assert costume.image_manager.image_index == 1
    assert costume.get_image().get_size() == (40, 40)
    costume.animate(loop=True)
    assert costume.is_animated
    assert costume.loop


def test_missing_case_sensitive_and_desktop_paths_fail_clearly() -> None:
    _reset()
    world = World(160, 120)
    actor = Actor((10, 10), world=world)

    for invalid_path in (
        "images/Player.png",
        "images/not-uploaded.png",
        "C:\\Users\\student\\Pictures\\player.png",
    ):
        try:
            actor.add_costume(invalid_path)
        except Exception as error:
            message = str(error)
            assert invalid_path in message or "File" in message
        else:
            raise AssertionError(f"Invalid browser path unexpectedly loaded: {invalid_path}")


def test_project_validator_reports_typical_web_export_problems() -> None:
    issues = ProjectValidator(Path("/project"), Path("/project/main.py")).validate()
    issue_codes = {issue.code for issue in issues}
    web_errors = {issue.code for issue in issues if issue.web_severity == Severity.ERROR}

    assert IssueCode.PROBLEMATIC_IMPORT in web_errors
    assert IssueCode.ABSOLUTE_PATH in web_errors
    assert IssueCode.FILE_WRITE_IO in issue_codes
    assert IssueCode.UNSUPPORTED_IMAGE_FORMAT in issue_codes


def test_reset_and_reload_of_uploaded_assets() -> None:
    _reset()
    first_world = World(100, 80)
    first_actor = Actor((10, 10), world=first_world)
    first_actor.add_costume("images/player.png")

    _reset()
    second_world = World(100, 80)
    second_actor = Actor((10, 10), world=second_world)
    second_actor.add_costume("images/player.png")

    assert second_actor.costume.get_image().get_size() == (40, 40)


async def test_timers_fire_during_browser_frame_updates() -> None:
    _reset()
    world = World(100, 80)
    calls = []
    ActionTimer(2, lambda: calls.append("once"))
    loop_timer = LoopActionTimer(2, lambda: calls.append("loop"))
    world.app.platform.poll_events = lambda: []
    world.app.platform.get_mouse_pos = lambda: (0, 0)

    for _ in range(5):
        await world.app._update()

    loop_timer.unregister()
    assert calls.count("once") == 1
    assert calls.count("loop") == 2


async def test_frame_budget_includes_rendering_without_changing_actor_steps() -> None:
    _reset()
    world = World(100, 80)
    world.fps = 50

    class MovingActor(Actor):
        def act(self):
            self.move(1)

    actor = MovingActor((20, 20), world=world)
    app = world.app
    app.platform.poll_events = lambda: []
    app.platform.get_mouse_pos = lambda: (0, 0)
    app._skip_frame_delay = True
    await app._update()
    frame_before = world.frame
    position_before = actor.position
    clock = [100.0]
    render_cost = [0.008]
    waits = []

    def timed(callback, seconds):
        def run():
            callback()
            clock[0] += seconds()
        return run

    async def record_wait(seconds, skip_delay):
        waits.append(seconds)

    async def yield_once():
        await asyncio.sleep(0)

    app_module = importlib.import_module("miniworlds.base.app")
    with (
        patch.object(app_module.time, "perf_counter", lambda: clock[0]),
        patch.object(world.event_manager, "act_all",
                     timed(world.event_manager.act_all, lambda: 0.005)),
        patch.object(world._mainloop, "repaint",
                     timed(world._mainloop.repaint, lambda: render_cost[0])),
        patch.object(app, "display_repaint",
                     timed(app.display_repaint, lambda: 0.003)),
        patch.object(app.platform, "wait_for_frame", record_wait),
        patch.object(app.platform, "yield_mainloop", yield_once),
    ):
        await app._update()
        render_cost[0] = 0.030
        await app._update()

    assert len(waits) == 2
    assert abs(waits[0] - 0.004) < 1e-9
    assert waits[1] == 0
    assert world.frame == frame_before + 2
    assert actor.position == (position_before[0], position_before[1] - 2)


async def test_event_dispatch() -> None:
    _reset()

    class MessageWorld(World):
        def __init__(self):
            self.messages = []
            super().__init__(120, 80)

        def on_message(self, message):
            self.messages.append(message)

    world = MessageWorld()
    world.send_message("pyodide-message")
    world.app.platform.poll_events = lambda: []
    world.app.platform.get_mouse_pos = lambda: (0, 0)
    await world.app._update()

    assert world.messages == ["pyodide-message"]


async def test_browser_keyboard_event_reaches_student_handler() -> None:
    _reset()

    class KeyboardWorld(World):
        def __init__(self):
            self.keys = []
            super().__init__(120, 80)

        def on_key_down(self, keys):
            self.keys.extend(keys)

    world = KeyboardWorld()
    events = [pygame.event.Event(pygame.KEYDOWN, {"unicode": "a", "key": pygame.K_a})]
    world.app.platform.poll_events = lambda: events
    world.app.platform.get_mouse_pos = lambda: (0, 0)
    await world.app._update()

    assert "a" in world.keys


async def test_browser_mouse_click_and_wheel_reach_student_handlers() -> None:
    _reset()

    class MouseWorld(World):
        def __init__(self):
            self.events = []
            super().__init__(120, 80)

        def on_mouse_left_down(self, position):
            self.events.append(("left_down", position))

        def on_mouse_left_up(self, position):
            self.events.append(("left_up", position))

        def on_wheel_up(self, position):
            self.events.append(("wheel_up", position))

    world = MouseWorld()
    events = [
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": (12, 15)}),
        pygame.event.Event(pygame.MOUSEBUTTONUP, {"button": 1, "pos": (12, 15)}),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 4, "pos": (12, 15)}),
    ]
    world.app.platform.poll_events = lambda: events
    world.app.platform.get_mouse_pos = lambda: (12, 15)
    await world.app._update()

    assert ("left_down", (12, 15)) in world.events
    assert ("left_up", (12, 15)) in world.events
    assert ("wheel_up", (12, 15)) in world.events


async def test_modal_dialog_blocks_browser_events_and_supports_keyboard_choice() -> None:
    _reset()

    class DialogWorld(World):
        def __init__(self):
            self.clicks = []
            self.keys = []
            super().__init__(160, 120)

        def on_mouse_left(self, position):
            self.clicks.append(position)

        def on_key_down_a(self):
            self.keys.append("a")

    world = DialogWorld()
    dialog = world.dialog.choicebox("Choose one", choices=["Alpha", "Beta", "Gamma"])
    world.event_manager.handler.handle_event("mouse_left", (10, 10))
    world.event_manager.handler.handle_event("key_down_a", None)
    world.app.platform.poll_events = lambda: [
        pygame.event.Event(pygame.KEYDOWN, {"unicode": "", "key": pygame.K_DOWN}),
        pygame.event.Event(pygame.KEYUP, {"unicode": "", "key": pygame.K_DOWN}),
        pygame.event.Event(pygame.KEYDOWN, {"unicode": "", "key": pygame.K_RETURN}),
    ]
    world.app.platform.get_mouse_pos = lambda: (10, 10)

    await world.app._update()

    assert dialog.value == "Beta"
    assert world.clicks == []
    assert world.keys == []


async def test_docked_toolbar_input_widget_gets_focus_and_text() -> None:
    _reset()

    world = World(160, 120)
    toolbar = Toolbar()
    world.camera.add_right(toolbar, size=100)
    input_widget = Input((0, 0))
    toolbar.add(input_widget)

    world.app.platform.poll_events = lambda: []
    world.app.platform.get_mouse_pos = lambda: (0, 0)
    await world.app._update()

    # Click into the input field: the click position is a window-global
    # screen position inside the docked toolbar.
    click_pos = input_widget.position_manager.get_screen_rect().center
    world.app.platform.poll_events = lambda: [
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": click_pos}),
        pygame.event.Event(pygame.MOUSEBUTTONUP, {"button": 1, "pos": click_pos}),
    ]
    await world.app._update()

    assert input_widget.has_focus

    # Composed text arrives through TEXTINPUT events; several characters
    # can arrive within the same frame.
    world.app.platform.poll_events = lambda: [
        pygame.event.Event(pygame.TEXTINPUT, {"text": "ä"}),
        pygame.event.Event(pygame.TEXTINPUT, {"text": "b"}),
    ]
    await world.app._update()

    assert input_widget.current_input == "äb"

    world.app.platform.poll_events = lambda: [
        pygame.event.Event(pygame.KEYDOWN, {"unicode": "", "key": pygame.K_BACKSPACE}),
        pygame.event.Event(pygame.KEYUP, {"unicode": "", "key": pygame.K_BACKSPACE}),
    ]
    await world.app._update()

    assert input_widget.current_input == "ä"


async def test_screenshot_writes_to_virtual_browser_filesystem() -> None:
    _reset()
    output = Path("/project/student-screenshot.png")
    output.unlink(missing_ok=True)
    world = World(96, 64)
    world.add_background((15, 25, 35))
    world.app.platform.poll_events = lambda: []
    world.app.platform.get_mouse_pos = lambda: (0, 0)
    await world.app._update()
    world.screenshot(str(output))

    assert output.is_file()
    assert output.read_bytes().startswith(b"\x89PNG")
    output.unlink()


def test_missing_sound_reports_export_problem_without_crashing_app() -> None:
    _reset()
    world = World(100, 80)

    try:
        world.sound.play("sounds/not-uploaded.wav")
    except Exception as error:
        assert "sound" in str(error).lower() or "file" in str(error).lower()
    else:
        raise AssertionError("Missing browser sound unexpectedly played")

    assert world.app.running_world is world


def test_font_cache_survives_host_font_restart() -> None:
    manager = FontManager(None)
    manager.font_size = 16
    previous = manager.font
    assert manager.font is previous
    pygame.font.quit()
    pygame.font.init()
    assert manager.font is not previous
    assert manager.get_text_width("Score") > 0


def test_audio_is_lazy_and_sound_loading_survives_restart() -> None:
    path = "/project/silence.wav"
    with wave.open(path, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(22050)
        sound.writeframes(b"\x00\x00" * 2205)
    for _ in range(2):
        pygame.quit()
        _reset()
        world = World(80, 60)
        assert pygame.display.get_init()
        assert pygame.font.get_init()
        assert not pygame.mixer.get_init(), "World eagerly initialized audio"
        world.app.sound_manager.register_sound(path)
        assert pygame.mixer.get_init()
        assert pygame.mixer.get_num_channels() == 64
    Path(path).unlink()


async def test_world_run_schedules_inside_pyodide_loop() -> None:
    _reset()
    world = World(128, 96)
    app_run_called = False

    async def fake_app_run(*args, **kwargs):
        nonlocal app_run_called
        app_run_called = True

    world.app.run = fake_app_run
    world.run()
    await asyncio.sleep(0)

    assert app_run_called


async def test_web_fullscreen_program_keeps_world_sized_canvas() -> None:
    _reset()
    world = World(128, 96)
    world.add_background((10, 20, 30))
    Rectangle((20, 20), 30, 20, world=world)

    # Capture the mainloop task that world.run() schedules in Pyodide's
    # running loop. SDL's SCALED mode used to block inside the editor's
    # worker before the first frame could be drawn.
    tasks = []
    previous_hook = getattr(builtins, "_h5p_register_background_task", None)
    builtins._h5p_register_background_task = tasks.append
    try:
        world.run(fullscreen=True)
        for _ in range(200):
            if tasks:
                break
            await asyncio.sleep(0.01)
        assert tasks, "run() did not schedule its mainloop"
        for _ in range(300):
            if world.app._mainloop_started and world.frame >= 2:
                break
            await asyncio.sleep(0.01)

        assert pygame.display.get_surface().get_size() == (128, 96)
        assert world.frame >= 2

        # The drawing buffer stays world-sized, but fullscreen now stretches
        # the host canvas element via CSS to the window's inner size.
        from js import document, window as js_window

        canvas = document.getElementById("canvas")
        assert canvas.style.width == f"{int(js_window.innerWidth)}px"
        assert canvas.style.height == f"{int(js_window.innerHeight)}px"

        world.app.quit()
        await asyncio.wait_for(tasks[0], timeout=5)
        assert not world.app._mainloop_started
    finally:
        if previous_hook is None:
            delattr(builtins, "_h5p_register_background_task")
        else:
            builtins._h5p_register_background_task = previous_hook


async def test_web_frame_updates_and_canvas_rendering() -> None:
    _reset()
    world = World(128, 96)
    world.add_background((10, 20, 30))
    actor = Rectangle((20, 20), 30, 20, world=world)
    actor.fill_color = (220, 40, 50)
    yielded_frames = 0

    async def count_yield():
        nonlocal yielded_frames
        yielded_frames += 1
        await asyncio.sleep(0)

    world.app.platform.yield_mainloop = count_yield
    world.app.prepare_mainloop()
    world.backgrounds._init_display()
    world._mainloop.dirty_all()
    for _ in range(3):
        await world.app._update()

    assert world.app.platform.is_web()
    assert yielded_frames >= 3
    assert world.frame >= 3
    assert pygame.display.get_surface() is not None
    assert all(size > 0 for size in pygame.display.get_surface().get_size())
    assert world.background.surface.get_size() == (128, 96)


def test_survivor_queries_pooling_and_offscreen_collisions() -> None:
    _reset()
    world = World(160, 120)
    class SwarmEnemy(Actor):
        def act(self):
            self.moves = getattr(self, "moves", 0) + 1
        def on_think(self):
            self.thoughts = getattr(self, "thoughts", 0) + 1
    enemy = SwarmEnemy((900, 900), world=world)
    enemy.collision_group = "enemy"
    enemy.think_interval = 3
    assert world.find_nearest((0, 0), SwarmEnemy) is enemy
    assert world.query_radius((900, 900), 0, SwarmEnemy) == [enemy]
    pool = ActorPool(lambda: Actor((0, 0), world=world), initial_size=2, max_size=2)
    shot = pool.acquire((900, 900))
    manager = shot.position_manager
    shot.collision_type = "rect"
    shot.collision_targets = {"enemy"}
    shot.collision_worldwide = True
    assert shot.detect_all() == [enemy]
    pool.release(shot)
    assert shot not in world.query_radius((900, 900), 30)
    assert shot.detect_collisions() == []
    assert pool.acquire((900, 900)) is shot
    assert shot.position_manager is manager
    shot.move_towards_fast((903, 904), 100)
    assert shot.position == (903, 904)
    for frame in range(12):
        world.frame = frame
        world.event_manager.act_all()
    assert enemy.moves == 12 and enemy.thoughts == 4
    pool.clear()


def test_physics_world_simulates_gravity_with_pymunk_wasm() -> None:
    # run.py installs pymunk from PyPI (pyemscripten wheel) into Pyodide 314.
    assert pymunk.version == "7.4.0"
    _reset()
    world = PhysicsWorld(160, 120)
    world.gravity = (0, 240)
    ball = Circle((80, 20), 10)
    start_y = ball.y

    for _ in range(12):
        world.simulate_all_physics_actors()

    assert ball.y > start_y
    assert ball in world.physics_actors
    assert world.damping == 0.9
    world.damping = 0.5
    assert world.space.damping == 0.5

    ball.remove()
    assert ball not in world.physics_actors


def test_physics_collision_callbacks_fire_in_pyodide() -> None:
    _reset()
    world = PhysicsWorld(220, 140)
    world.gravity = (0, 0)
    world.damping = 1

    touched = []

    class Ball(Circle):
        def on_touching_ball(self, other, info):
            touched.append(other)

    left = Ball((55, 70), 14)
    left.physics.shape_type = "circle"
    left.physics.velocity_x = 150
    right = Ball((165, 70), 14)
    right.physics.shape_type = "circle"
    right.physics.velocity_x = -150

    for _ in range(60):
        world.simulate_all_physics_actors()

    # Both balls are Ball instances with on_touching_ball, so each callback
    # sees the other ball when the pymunk "begin" collision fires.
    assert right in touched
    assert left in touched


def test_shared_sprite_transforms_survive_mutation_and_budget_eviction() -> None:
    from miniworlds.appearances.managers.surface_cache import SurfaceCache
    cache = SurfaceCache(4096)
    source = pygame.Surface((8, 8), pygame.SRCALPHA)
    source.fill((255, 0, 0))
    render = lambda: pygame.transform.scale(source, (32, 32))
    first = cache.transform("scale", source, (32, 32), render)
    first.fill((0, 0, 255))
    second = cache.transform("scale", source, (32, 32), render)
    assert second.get_at((0, 0))[:3] == (255, 0, 0)
    source.fill((0, 255, 0))
    assert cache.transform("scale", source, (32, 32), render).get_at((0, 0))[:3] == (0, 255, 0)
    assert cache.bytes_used <= 4096
    cache.set_budget(0)
    assert cache.bytes_used == 0


def test_miniworlds_data_list_world_loads_from_pypi_in_browser() -> None:
    # miniworlds-data is installed by name from PyPI (see runner.html), so
    # this proves the published wheel imports and runs inside Pyodide.
    _reset()
    from js import window

    install_error = getattr(window, "pyodideDataInstallError", None)
    assert not install_error, f"miniworlds-data install failed: {install_error}"
    from miniworlds_data import ListWorld

    world = ListWorld([5, 2, 9, 1, 6, 3], cell_width=40, bar_height=80)
    assert world.length == 6
    assert world.values == [5, 2, 9, 1, 6, 3]
    assert world.compare(0, 1) is True
    world.swap(0, 1)
    assert world.values == [2, 5, 9, 1, 6, 3]
    assert not world.is_sorted()
    world.mark_sorted(0)
    world.reset_all()


async def test_web_scaled_canvas_maps_pointer_to_world_coordinates() -> None:
    """A CSS-stretched canvas keeps mouse coordinates in buffer pixels."""
    _reset()

    class ScaledWorld(World):
        def __init__(self):
            self.clicks = []
            super().__init__(128, 96)

        def on_mouse_left_down(self, position):
            self.clicks.append(position)

    world = ScaledWorld()
    tasks = []
    previous_hook = getattr(builtins, "_h5p_register_background_task", None)
    builtins._h5p_register_background_task = tasks.append
    try:
        world.run(fullscreen=True)
        for _ in range(300):
            if world.app._mainloop_started and world.frame >= 1:
                break
            await asyncio.sleep(0.01)
        assert world.frame >= 1

        try:
            from js import MouseEvent, document
            from pyodide.ffi import to_js
        except ImportError:
            return  # no DOM (web worker): the CSS scaling is a no-op there

        canvas = document.getElementById("canvas")
        rect = canvas.getBoundingClientRect()
        center_x = rect.left + rect.width / 2
        center_y = rect.top + rect.height / 2
        # SDL tracks the cursor from mousemove events; the click handler
        # takes its position from that state, so move first.
        canvas.dispatchEvent(
            MouseEvent.new(
                "mousemove",
                to_js(
                    {
                        "clientX": center_x,
                        "clientY": center_y,
                        "button": 0,
                        "buttons": 0,
                        "bubbles": True,
                    }
                ),
            )
        )
        await asyncio.sleep(0.2)
        canvas.dispatchEvent(
            MouseEvent.new(
                "mousedown",
                to_js(
                    {
                        "clientX": center_x,
                        "clientY": center_y,
                        "button": 0,
                        "buttons": 1,
                        "bubbles": True,
                    }
                ),
            )
        )
        for _ in range(300):
            if world.clicks:
                break
            await asyncio.sleep(0.01)
        assert world.clicks, "synthetic DOM mouse event did not reach the world"
        # The canvas is CSS-stretched to the window size while the buffer
        # stays 128x96; Emscripten maps CSS pixels back to buffer pixels.
        x, y = world.clicks[0]
        assert abs(x - 64) <= 2 and abs(y - 48) <= 2, world.clicks[0]

        world.app.quit()
        await asyncio.wait_for(tasks[0], timeout=5)
    finally:
        if previous_hook is None:
            delattr(builtins, "_h5p_register_background_task")
        else:
            builtins._h5p_register_background_task = previous_hook


TESTS = [
    test_survivor_queries_pooling_and_offscreen_collisions,
    test_shared_sprite_transforms_survive_mutation_and_budget_eviction,
    test_physics_world_simulates_gravity_with_pymunk_wasm,
    test_physics_collision_callbacks_fire_in_pyodide,
    test_pixel_world_actor_and_costume,
    test_collision_and_removal,
    test_self_detection_and_moose_group_avoidance,
    test_tiled_world_movement_and_detection,
    test_blockable_grid_movement_uses_world_coordinates,
    test_hex_costumes_and_neighbor_picking,
    test_uploaded_project_supports_local_modules_and_data_files,
    test_nested_package_and_unicode_text_survive_upload,
    test_relative_image_paths_and_extension_lookup,
    test_multiple_uploaded_images_can_be_switched_and_animated,
    test_missing_case_sensitive_and_desktop_paths_fail_clearly,
    test_project_validator_reports_typical_web_export_problems,
    test_reset_and_reload_of_uploaded_assets,
    test_timers_fire_during_browser_frame_updates,
    test_frame_budget_includes_rendering_without_changing_actor_steps,
    test_event_dispatch,
    test_browser_keyboard_event_reaches_student_handler,
    test_browser_mouse_click_and_wheel_reach_student_handlers,
    test_modal_dialog_blocks_browser_events_and_supports_keyboard_choice,
    test_docked_toolbar_input_widget_gets_focus_and_text,
    test_screenshot_writes_to_virtual_browser_filesystem,
    test_missing_sound_reports_export_problem_without_crashing_app,
    test_audio_is_lazy_and_sound_loading_survives_restart,
    test_font_cache_survives_host_font_restart,
    test_world_run_schedules_inside_pyodide_loop,
    test_web_fullscreen_program_keeps_world_sized_canvas,
    test_web_frame_updates_and_canvas_rendering,
    test_miniworlds_data_list_world_loads_from_pypi_in_browser,
    test_web_scaled_canvas_maps_pointer_to_world_coordinates,
]


def _report_progress(name: str) -> None:
    try:
        from js import window
    except ImportError:
        return
    window.pyodideTestProgress = name


async def run_suite() -> str:
    results = []
    for test in TESTS:
        _report_progress(test.__name__)
        try:
            result = test()
            if asyncio.iscoroutine(result):
                await asyncio.wait_for(result, timeout=15)
        except Exception:
            results.append(
                {
                    "name": test.__name__,
                    "status": "failed",
                    "traceback": traceback.format_exc(),
                }
            )
        else:
            results.append({"name": test.__name__, "status": "passed"})
        finally:
            _reset()

    _report_progress("finished")
    failed = sum(result["status"] == "failed" for result in results)
    return json.dumps(
        {
            "status": "failed" if failed else "passed",
            "passed": len(results) - failed,
            "failed": failed,
            "results": results,
        }
    )
