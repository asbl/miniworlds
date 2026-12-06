# miniworlds

**miniworlds** lets you create 2D mini worlds and games in Python: pixel-based
scenes, tile worlds (e.g. rogue-likes), hex boards and processing-style
graphics.

It is a 2D engine inspired by Greenfoot and gamegrid, based on Python 3 and
pygame-ce (pymunk for physics). **miniworlds** is the successor of
*[miniworldmaker][miniworldmaker]*.

[![PyPI version][badge-pypi]][pypi]
[![Python versions][badge-pyversions]][pypi]
[![Tests][badge-tests]][actions]
[![License: MIT][badge-license]][license]

**Try it in the browser (no installation needed):**
<https://editor.opencoding.de/>

Requires Python 3.10 or newer.

## Contents

- [Features](#features)
- [Installation](#installation)
- [First program](#first-program)
- [Documentation](#documentation)
- [Examples](#examples)
- [Sub-libraries](#sub-libraries)
- [Tools: browser editor, Thonny plugin, backend](#tools-browser-editor-thonny-plugin-backend)
- [This repository](#this-repository)
- [Development](#development)
- [License](#license)

## Features

- Pixel worlds, tile worlds (rogue-likes, jump'n'run) and hex worlds for
  board games
- Costumes, animations and processing-style drawing with shapes and
  pixel-level image processing
- Music and sound effects
- Built-in interface elements: console, toolbar, dialogs and widgets such as
  number displays, labels and buttons
- Camera scrolling, mouse and keyboard events, and a Greenfoot-like
  experimentation mode for IDEs
- Physics through the `miniworlds-physics` sub-library (pymunk)
- The same programs run on the desktop and in the browser (Pyodide), e.g. in
  [miniworlds-editor][editor]

## Installation

Latest release: <https://github.com/asbl/miniworlds/releases/latest> – see
[source/CHANGELOG.md](source/CHANGELOG.md) for what changed.

```sh
pip install miniworlds
```

Upgrade an existing installation:

```sh
pip install --upgrade miniworlds
```

`pygame-ce` and `numpy` are installed automatically. Optional add-ons such as
the robot, turtle, physics or data libraries are listed under
[Sub-libraries](#sub-libraries).

## First program

A circle that you move with the arrow keys. The program needs no image files,
so you can save it as `main.py` in an empty folder and run `python main.py`:

```python
from miniworlds import Circle, World

world = World(400, 240)
world.add_background((235, 245, 255))

player = Circle((200, 120), 20)
player.fill_color = (30, 100, 220)


@player.register
def on_key_pressed_left(self):
    self.x -= 4


@player.register
def on_key_pressed_right(self):
    self.x += 4


world.run()
```

Click inside the world and hold an arrow key to move the circle. Costumes and
backgrounds load their images relative to the program file, for example
`add_costume("images/player.png")`. Such images ship with the
[examples](#examples) repository.

Larger programs are usually written class-based; both styles are supported and
used throughout the documentation:

```python
from miniworlds import Circle, World


class MyWorld(World):
    def on_setup(self):
        self.add_background((235, 245, 255))
        Player((200, 120))


class Player(Circle):
    def on_setup(self):
        self.radius = 20
        self.fill_color = (30, 100, 220)

    def on_key_pressed_left(self):
        self.x -= 4

    def on_key_pressed_right(self):
        self.x += 4


world = MyWorld(400, 240)
world.run()
```

## Documentation

The documentation is available in [German](https://miniworldmaker.de/de/)
and [English](https://miniworldmaker.de/en/).

- [Browser editor guide][doc-editor] — run a template and save your work.
- [Your first world][doc-first-world] — write and run a program without
  additional image files.
- [Tutorials][doc-tutorials] — choose a project or follow the drawing course.
- [Project guides][doc-guides] — build a game or add a feature.
- [API reference][doc-api] — look up classes such as [World][api-world] and
  [Actor][api-actor].

## Examples

The runnable examples live in a separate repository,
[asbl/miniworlds_examples][examples], with two styles per topic:
`objects_first` (short scripts) and `classes_first` (classes, one actor per
class). Snippets from the course are in `snippets`.

| Example | Preview | Source |
| --- | --- | --- |
| Top-down shooter | [![asteroids][img-asteroids]][vid-asteroids] | [asteroids][ex-asteroids] |
| Tile-based RPG | [![rpg][img-rpg]][vid-rpg] | [rpg][ex-rpg] |
| Image processing (edges) | ![edges][img-edge] | [edge detection][ex-edge] |
| Physics sandbox | [![physics][img-physics]][vid-physics] | [crazy machines][ex-crazy] |
| Joints | [![joints][img-joints]][vid-joints] | [physics worlds][api-physics] |
| Angry-Birds-like | [![angry birds][img-angry]][vid-angry] | [angry][ex-angry] |
| Hex boardgame | [![hex board][img-hex]][vid-hex] | [hex tutorial][doc-hex] |

Click a preview to play the example as a video inline.

After a clone you can check out the examples into `libraries/examples` with
`git submodule update --init libraries/examples` (or clone with
`--recurse-submodules`). Other git-based workflows use
`invoke examples.checkout`.

## Sub-libraries

Each library is optional and installed separately:

| Library | Install | Description |
| --- | --- | --- |
| [miniworlds-robot][lib-robot] | `pip install miniworlds-robot` | Grid robot for algorithmic thinking |
| [miniworlds-data][lib-data] | `pip install miniworlds-data` | Visual data structures (list, stack, tree) |
| [miniworlds-physics][lib-physics] | `pip install miniworlds-physics` | Physics simulation based on pymunk |
| [miniworlds-turtle][lib-turtle] | `pip install miniworlds-turtle` | Re-implementation of Python's `turtle` |

## Tools: browser editor, Thonny plugin, backend

### Browser editor: miniworlds-editor

**miniworlds-editor** is a static browser app (Pyodide, CodeMirror 6) for
writing and running miniworlds programs without any installation:

- Try it: <https://editor.opencoding.de/>
- Source: [asbl/miniworlds-editor][editor]
- Development, deployment and embedding: see its own README and `docs/`

How the editor and this engine fit together: each editor project pins an
engine version and installs it from PyPI (`micropip install
miniworlds==<version>`). Nothing in that build refers to this repository, so a
new engine release reaches the editor as soon as it is published to PyPI.
Editor features rely on stable engine interfaces: autocompletion and hints use
`miniworlds.tools.api_index`, `code_hints` and `class_model`; the Greenfoot-like
world view uses `ScenarioHost` (documented from 4.4.0.14). Changes to those
interfaces should therefore be made compatible and mentioned in
[source/CHANGELOG.md](source/CHANGELOG.md).

### Optional classroom backend

For saving projects in class, project codes and administration there is a
separate, optional service: [asbl/miniworlds-editor-backend][backend]. It is
neither needed to run the editor nor part of this repository.

### Thonny plugin

A German learning plugin with E2/Q1 modes, project templates, event help,
media management and code checks is maintained in this repository under
[libraries/thonny-miniworlds](libraries/thonny-miniworlds/README.md).

## This repository

| Path | Content |
| --- | --- |
| `source/` | the Python package `miniworlds` and `CHANGELOG.md` |
| `docs/` | Sphinx sources of the documentation (German/English) |
| `libraries/` | Thonny plugin and optional sub-libraries as submodules |
| `test/` | unit, visual and browser (Pyodide) tests |
| `tasks.py` | Invoke tasks for tests, docs, release and Docker images |

The engine boundaries are documented in
[DEVELOP.md](DEVELOP.md#repository-boundaries): this checkout owns the Python
engine, its documentation and its desktop/Pyodide validation.

## Development

Everything runs through the Docker-based Invoke tasks, see
[DEVELOP.md](DEVELOP.md):

```sh
invoke tests.run        # all tests
invoke tests.unit       # unit tests only
invoke tests.visual     # rendering and behaviour tests
invoke build.docs       # build the documentation locally
```

## License

MIT, see [LICENSE.txt](LICENSE.txt). Media in the examples repository has its
own licenses, see there.

[miniworldmaker]: https://github.com/asbl/miniworldmaker
[examples]: https://github.com/asbl/miniworlds_examples
[editor]: https://github.com/asbl/miniworlds-editor
[backend]: https://github.com/asbl/miniworlds-editor-backend
[lib-robot]: https://github.com/asbl/miniworlds-robot
[lib-data]: https://github.com/asbl/miniworlds-data
[lib-physics]: https://github.com/asbl/miniworlds-physics
[lib-turtle]: https://github.com/asbl/miniworlds-turtle
[api-world]: https://miniworldmaker.de/en/api/world.html
[api-actor]: https://miniworldmaker.de/en/api/actor.html
[api-physics]: https://miniworldmaker.de/en/api/world_physics.html
[badge-pypi]: https://img.shields.io/pypi/v/miniworlds.svg
[badge-pyversions]: https://img.shields.io/pypi/pyversions/miniworlds.svg
[badge-tests]: https://github.com/asbl/miniworlds/actions/workflows/tests.yml/badge.svg
[actions]: https://github.com/asbl/miniworlds/actions/workflows/tests.yml
[badge-license]: https://img.shields.io/badge/license-MIT-blue.svg
[license]: LICENSE.txt
[pypi]: https://pypi.org/project/miniworlds/
[doc-editor]: https://miniworldmaker.de/en/tutorial/browser_editor.html
[doc-first-world]: https://miniworldmaker.de/en/tutorial/first_world.html
[doc-tutorials]: https://miniworldmaker.de/en/tutorial/
[doc-guides]: https://miniworldmaker.de/en/patterns/
[doc-api]: https://miniworldmaker.de/en/api/
[doc-hex]: https://miniworldmaker.de/en/tutorial/hex_world.html
[ex-asteroids]: https://github.com/asbl/miniworlds_examples/tree/main/classes_first/asteroids
[ex-rpg]: https://github.com/asbl/miniworlds_examples/tree/main/classes_first/rpg
[ex-edge]: https://github.com/asbl/miniworlds_examples/blob/main/processing/53_edge_detection.py
[ex-crazy]: https://github.com/asbl/miniworlds_examples/tree/main/classes_first/crazy_machines
[ex-angry]: https://github.com/asbl/miniworlds_examples/tree/main/classes_first/angry
[img-asteroids]: docs/source/_images/asteroids.png
[img-rpg]: docs/source/_images/examples_rpg.png
[img-edge]: docs/source/_images/sunflower9_edge.png
[img-physics]: docs/source/_images/physics_sim.png
[img-joints]: docs/source/_images/joints1.png
[img-angry]: docs/source/_images/angry_birds.png
[img-hex]: docs/source/_images/hexboard.png
[vid-asteroids]: docs/source/_static/asteroids.mp4
[vid-rpg]: docs/source/_static/rpg1.mp4
[vid-physics]: docs/source/_static/physics_sim.mp4
[vid-joints]: docs/source/_static/joints.mp4
[vid-angry]: docs/source/_static/angry.mp4
[vid-hex]: docs/source/_static/hex_boardgame_short.mp4
