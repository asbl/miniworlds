# Tutorial: Maze Game

In this chapter, we’ll build a maze game step by step.

![Maze Game – Step One](../_images/maze_tiles.png)

The technique of creating a tilemap is common in many games. Once you've learned it here, you can apply it in your own projects.

* **Based on**: `https://github.com/electronstudio/pygame-zero-book`
* **License**: Attribution-NonCommercial-ShareAlike 4.0 International

## Before you start

The steps build one program with three image files: `player.png`, `wall.png`
and `enemy.png`. Download them from the
[maze example](https://github.com/asbl/miniworlds_examples/tree/main/classes_first/maze/images)
and save them in an `images` folder next to your program. If you only want to
see the finished game, open the
[maze project](https://github.com/asbl/miniworlds_examples/tree/main/classes_first/maze)
in the browser editor or run it locally from the examples repository.

---

## Step 1: Load Actors from a Tilemap

A tilemap uses a small number of images (tiles) that are drawn multiple times to create a large game level (the map). This saves effort in creating graphics and makes level design easier to manage. In this example, we’ll create a maze level.

Save the three image files in an `images` folder next to your program:

```
maze
|
|--images
|----player.png
|----wall.png
|----enemy.png
|--main.py
```

Now let’s set up the framework for the game.

### Create a World

Use this basic structure for your game. `TiledWorld(8, 8, tile_size=64)`
creates a world with 8 by 8 tiles of 64 pixels each, and the last line
`world.run()` starts the game.

```python
from miniworlds import TiledWorld

world = TiledWorld(8, 8, tile_size=64)
world.add_background((0, 0, 0, 255))

# Your code here

world.run()
```

### Create Actor Subclasses

Create a subclass for each **type** of actor:

```python
from miniworlds import Actor


class Player(Actor):
    def on_setup(self):
        self.add_costume("images/player.png")
        self.layer = 1


class Wall(Actor):
    def on_setup(self):
        self.add_costume("images/wall.png")


class Enemy(Actor):
    def on_setup(self):
        self.add_costume("images/enemy.png")
        self.layer = 1
```

`self.add_costume` adds a costume to the actor, based on an image (e.g. `"player"`, `"wall"` – file extensions like `.png` or `.jpeg` can be omitted), or a color defined as an (r, g, b, a) tuple.

### Create a Tilemap

A tilemap is a 2D list that defines where each actor should be placed.

* 0: Empty
* 1: Wall
* 2: Player
* 3: Enemy

```python
tiles = [None, Wall, Player, Enemy]

maze = [
    [1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1, 2, 0, 1],
    [1, 0, 1, 0, 1, 1, 0, 1],
    [1, 0, 1, 0, 0, 0, 0, 1],
    [1, 0, 1, 0, 1, 0, 0, 1],
    [1, 0, 1, 0, 1, 0, 0, 1],
    [1, 0, 1, 3, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1]
]
```

### Create Objects for Each Tile

Create actors for each tile. The class to be instantiated is looked up from the `tiles` list:

```python
@world.register
def on_setup(self):
    for row in range(len(maze)):
        for column in range(len(maze[row])):
            actor_cls = tiles[maze[row][column]]
            if actor_cls:
                actor_cls((column, row))
```

---

## Step 2: Movement

### Move the Player

In a `TiledWorld` the position `x`, `y` counts tiles, not pixels: `self.x -= 1`
moves the player one tile to the left. Add this to the `Player` class to move
the player:

```python
class Player(Actor):
    def on_setup(self):
        self.add_costume("images/player.png")
        self.layer = 1

    def on_key_down(self, keys):
        if "UP" in keys:
            self.y -= 1
        elif "DOWN" in keys:
            self.y += 1
        elif "LEFT" in keys:
            self.x -= 1
        elif "RIGHT" in keys:
            self.x += 1
```

### Block Movement

`self.detect(Wall)` returns the wall on the player's tile, or `None`. If a wall
is found, `self.undo_move()` puts the player back on the previous tile:

```python
def on_key_down(self, keys):
    if "UP" in keys:
        self.y -= 1
    elif "DOWN" in keys:
        self.y += 1
    elif "LEFT" in keys:
        self.x -= 1
    elif "RIGHT" in keys:
        self.x += 1
    if self.detect(Wall):
        self.undo_move()
```

---

## Create an Enemy

Create an `Enemy` class that follows the player. The enemy walks down until a
wall blocks it, then turns around:

```python
class Enemy(Actor):
    def on_setup(self):
        self.add_costume("images/enemy.png")
        self.velocity = 1
        self.layer = 1

    def act(self):
        self.y += self.velocity
        if self.detect(Wall):
            self.undo_move()
            self.velocity = -self.velocity
        if self.detect(Player):
            print("You were caught!")
            self.world.stop()
```

---

## The complete program

All steps in one file. Save it as `main.py` next to the `images` folder and run
it with `python main.py`:

```python
from miniworlds import Actor, TiledWorld


class Wall(Actor):
    def on_setup(self):
        self.add_costume("images/wall.png")


class Player(Actor):
    def on_setup(self):
        self.add_costume("images/player.png")
        self.layer = 1

    def on_key_down(self, keys):
        if "UP" in keys:
            self.y -= 1
        elif "DOWN" in keys:
            self.y += 1
        elif "LEFT" in keys:
            self.x -= 1
        elif "RIGHT" in keys:
            self.x += 1
        if self.detect(Wall):
            self.undo_move()


class Enemy(Actor):
    def on_setup(self):
        self.add_costume("images/enemy.png")
        self.velocity = 1
        self.layer = 1

    def act(self):
        self.y += self.velocity
        if self.detect(Wall):
            self.undo_move()
            self.velocity = -self.velocity
        if self.detect(Player):
            print("You were caught!")
            self.world.stop()


class Maze(TiledWorld):
    def on_setup(self):
        self.add_background((0, 0, 0, 255))

    def build_level(self):
        tiles = [None, Wall, Player, Enemy]
        maze = [
            [1, 1, 1, 1, 1, 1, 1, 1],
            [1, 0, 0, 0, 1, 2, 0, 1],
            [1, 0, 1, 0, 1, 1, 0, 1],
            [1, 0, 1, 0, 0, 0, 0, 1],
            [1, 0, 1, 0, 1, 0, 0, 1],
            [1, 0, 1, 0, 1, 0, 0, 1],
            [1, 0, 1, 3, 0, 0, 0, 1],
            [1, 1, 1, 1, 1, 1, 1, 1],
        ]
        for row in range(len(maze)):
            for column in range(len(maze[row])):
                actor_cls = tiles[maze[row][column]]
                if actor_cls:
                    actor_cls((column, row))


world = Maze(8, 8, tile_size=64)
world.build_level()
world.run()
```

---

## Summary

In this tutorial, you built a basic maze game with movable actors and a tilemap. With this foundation, you can add more features like scoring, levels, or smarter enemies.

The
[examples repository](https://github.com/asbl/miniworlds_examples/tree/main/classes_first/maze)
has a longer version of this game with keys, doors and a title screen.
