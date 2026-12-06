# Your first world

You will draw a circle and move it with the arrow keys. You can use the same
code in the browser editor or on your computer.

(project-setup)=

## Set up your project

**In the browser:** [Open the editor](https://editor.opencoding.de/) and choose
**My own world**, then open `main.py` in the file list. Replace its contents
with the code below and click **Run**. If the editor shows a paused world,
select **Program** mode. If a project is already open, use
**Project → Getting started … → My own world** to reach the start screen again.
A `?lang=de` or `?lang=en` in the address only takes effect together with a
template or a project ZIP; otherwise pick the language on the start screen.
The [editor guide](browser_editor.md) shows where to find the start screen,
console and project export.

**On your computer:** With Python 3.10 or newer installed, open a terminal and
install miniworlds:

```sh
python -m pip install miniworlds
```

Save the code below as `main.py` and run `python main.py` in that folder.
If your Python command is `python3` or `py`, use that command in both steps.

## Run the program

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

Click inside the world and hold the left or right arrow key. The blue circle
moves along the horizontal axis.

```{figure} ../_images/tutorial_objects_first_world.png
:alt: Blue circle in the middle of a light blue world

The first world before you move the circle.
```

- `World(400, 240)` creates a world 400 pixels wide and 240 pixels high.
- `Circle((200, 120), 20)` places a circle with radius 20 at the centre.
- `@player.register` connects each function to the circle. While you hold an
  arrow key, miniworlds calls the matching function. `self` is the circle.
- `world.run()` starts the world so it can draw and handle events.

## Change the program

Try changing both occurrences of `4` to `8` and run the program again.
The circle should move twice as far each time the function is called.

Then add an `on_key_pressed_up` function before `world.run()`. Decrease
`self.y` to make the circle move up. In a pixel world, `x` increases to the
right and `y` increases downwards.

Continue with [Worlds and backgrounds](02_00_world.md) in the
[Objects First tutorial](objects_first.md), or build a game with your own
classes in [Classes First](classes_first.md). If the program stops with an
error, see [Reading error messages](errors.md).
