# Experimenting from an IDE

`World.pause()`, `World.invoke(callback, *args, **kwargs)`, `World.refresh()` and
`World.resume()` are the public interface for interactive object calls.
`world.is_paused` reports whether a world is paused for experimenting. `stop()`
keeps its meaning; `start()` also ends an experiment pause.

```python
from miniworlds import World, Actor, ExperimentSession

world = World(400, 300)
figure = Actor((50, 50))
world.pause()
world.refresh()
world.invoke(figure.move, 10)
world.resume()
```

Return values come back directly and errors are passed on unchanged.

Pause stops frame 0 as well. Automatic actions, collisions, animations, timers
and game events do not run. Operating-system events such as closing the window
stay active while the app runs. Events for a paused world are dropped, not
collected for later. Other worlds keep running; to pause an application
completely, pause every world.

`refresh()` draws the current state without running a simulation step.
`invoke()` pauses before the call and stays paused after an error too. Changes
made before an error are kept and drawn. The interface supports synchronous
calls; coroutines are rejected.

## Object bank and program version

```python
session = ExperimentSession(world, source_version="hash-of-the-loaded-project")
handle = session.register(figure)
session.invoke(handle, "move", 10)
session.mark_source_changed("hash-of-the-changed-project")
status = session.describe(handle)
assert status["is_stale"]
```

`source_version` names the state of the project the world was built from. When
the editor changes, `mark_source_changed()` reports the new state without running
the pupil code again; the UI can then say that the code changed and the runtime
still works on the previous state.

The loaded version stays unchanged for the whole session. A host has to compute a
revision for every relevant project file and report changes. Old objects stay
callable with their previous code. When the editor returns to the reported state,
the difference disappears again.

Call `session.close()` when the backend ends and empty the object bank in the
frontend. Create a new session with a new source version only after the new
program loaded successfully. Every session has its own generation; handles from
another or from a closed session are invalid. A new `ExperimentSession` object on
its own does not reload any program code.

## Integration in Thonny

This interface belongs in the execution process. The UI does not import
miniworlds. IDE commands have to run on the thread that created the world and
runs the SDL main loop; `invoke()` checks that thread. Run `pause`, `resume` and
`refresh` there as well.

The desktop call `world.run()` still runs its own main loop. The Thonny adapter
under `libraries/thonny-miniworlds` installs a host internally that processes
commands between frames. It is active once the object lab starts an experiment
explicitly; pupil code needs no extra calls or imports. Pressing F5 runs the
program as before.

The UI and the execution process exchange jobs over a local channel protected by
a random token. Receiving and executing are separate: only the main loop executes
object operations. Every answer carries the session generation and the job id.
Stop and restart end the session; editor changes mark the runtime state as stale.
Long pupil calls still block the execution thread and can be cancelled with
Thonny's stop and restart.
