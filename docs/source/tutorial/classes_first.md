# Miniworlds tutorial (Classes First)

Build a game in which a blue player collects gold coins. You will define a
class for the player, give the world its own setup method and keep score.
Use [Your first world](first_world.md) to set up Python or the browser editor.
You can run every program here without downloading images.

## Define a player

`class Player(Circle)` defines a new kind of circle. Each time you create
a `Player`, miniworlds calls its `on_setup()` method. Miniworlds also calls
the keyboard methods by name while you hold an arrow key. Inside a method,
`self` is the player whose method is running.

```python
from miniworlds import Circle, World


class Player(Circle):
    def on_setup(self):
        self.fill_color = (30, 100, 220)

    def on_key_pressed_left(self):
        self.x = max(16, self.x - 4)

    def on_key_pressed_right(self):
        self.x = min(self.world.width - 16, self.x + 4)


world = World(400, 240)
world.add_background((235, 245, 255))
player = Player((60, 120), 16)
world.run()
```

Click inside the world and hold an arrow key. The circle moves four pixels
at a time. The limits in the methods leave room for its radius of 16 pixels.

```{figure} ../_images/tutorial_classes_player.png
:alt: Blue player on a light blue world

The world with one player.
```

## Put setup in the world class

Keep the import and the `Player` class. Replace everything after the class
with this code. `CoinGame` inherits from `World`, just as `Player`
inherits from `Circle`.

```python
class CoinGame(World):
    def on_setup(self):
        self.add_background((235, 245, 255))
        self.player = Player((60, 120), 16)


world = CoinGame(400, 240)
world.run()
```

The result looks the same. `world.run()` starts the game and calls the
world's `on_setup()` method. The method stores the player in `self.player`
so other methods on this world can refer to it.

## Add coins and keep score

Replace your program with the complete version below. Each `Coin` has the
same appearance. A coin is collected when the player detects it. The player
gets the score display through `self.world` and updates it with `inc()`.

```python
from miniworlds import Circle, Number, Text, World


class Coin(Circle):
    def on_setup(self):
        self.fill_color = (235, 170, 35)


class Player(Circle):
    def on_setup(self):
        self.fill_color = (30, 100, 220)

    def on_key_pressed_left(self):
        self.x = max(16, self.x - 4)

    def on_key_pressed_right(self):
        self.x = min(self.world.width - 16, self.x + 4)

    def on_key_pressed_up(self):
        self.y = max(16, self.y - 4)

    def on_key_pressed_down(self):
        self.y = min(self.world.height - 16, self.y + 4)

    def on_detecting_coin(self, coin):
        coin.remove()
        self.world.score.inc()


class CoinGame(World):
    def on_setup(self):
        self.add_background((235, 245, 255))
        label = Text((16, 16), "Score")
        label.origin = "topleft"
        label.color = (24, 40, 65)
        self.score = Number((92, 16), 0)
        self.score.origin = "topleft"
        self.score.color = (24, 40, 65)
        self.player = Player((60, 120), 16)
        for position in [(155, 120), (245, 175), (330, 90)]:
            Coin(position, 12)

    def on_key_down_r(self):
        self.reset()


world = CoinGame(400, 240)
world.run()
```

Use the four arrow keys to collect the coins. The score rises once for
each coin. Press **R** to reset the world. The world runs `on_setup()` again
to place the player, create the coins and set the score back to zero.

```{figure} ../_images/tutorial_classes_coins.png
:alt: Blue player, two gold coins and a score of one

The game after collecting the first coin.
```

Try placing a fourth coin by adding a position to the list in
`CoinGame.on_setup()`. For a larger example with actors that use classes,
continue with the [Maze game](../patterns/maze_game.md).
