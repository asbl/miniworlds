# Stopping the Program

At the end of a game or during a level transition, certain actions often need to
be performed —
like resetting the game field or pausing the game. The following commands are
available for that purpose:

* **`world.stop()`**: Pauses world updates, including calls to `act()`.
* **`world.start()`**: Resumes the game after a previous `stop()` command.
* **`world.is_running`**: A boolean variable you can use to check if the world
  is currently active.
* **`world.reset()`**: Clears the current world and re-creates it by calling
  everything defined in the `world.on_setup()` method.
* **`world.quit()`** closes the game window and ends the application.
