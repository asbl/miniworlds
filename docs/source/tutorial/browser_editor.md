# First steps in the browser editor

Write and run miniworlds programs in the browser. The editor loads Python and
miniworlds for you the first time you run a project.

## Run and change a game

1. [Open the crab template](https://editor.opencoding.de/?template=krabbe&lang=en).
2. Select **Experiment** above the world and click **Run**. Under **Add
   actor**, click **+ Krabbe**, then click in the world to place it. Do the
   same with **+ Wurm**, then click **Step** a few times.
3. Click **Stop**. In **Files**, open `classes/Krabbe.py` and change
   `self.move(2)` to `self.move(4)`. Click **Run** and **Step** again.
   The crab moves farther with each step.
4. Click **Download ZIP** at the top to keep a copy.

```{figure} ../_images/browser_editor_experiment.png
:alt: The crab's Python code on the left and the paused world on the right
:width: 100%

The crab template in Experiment mode. Change the speed in
`classes/Krabbe.py` and use **Step** to see how far the crab moves.
```

Next, [write your first world](first_world.md) from scratch.

## Open or import a project

[Open the editor](https://editor.opencoding.de/) and choose a starting
point. If you already have a project open, use **Project → Getting started …**
to return to this screen. The start screen also holds the language switch: a
`?lang=de` or `?lang=en` in the address only takes effect together with a
template or a project ZIP.

```{figure} ../_images/browser_editor_welcome.png
:alt: The start screen with options for a new world, importing and templates
:width: 480px

The start screen lets you open your own world, import a project or try a template.
```

- **My own world** opens an example with a blue figure that moves.
- **Import project …** opens a folder, a ZIP archive or Python files.
- **Start with a teacher code** opens a project from a code you were given.
- The templates let you start from a game such as Crab, Snake or Pong.

The editor normally uses `main.py` as the start file. If it asks you to
choose a file, select the one that starts your program.

## Find your way around

| Area | Use it to |
| --- | --- |
| **Files** | Open Python files and manage images and sounds |
| **Classes** | View your classes and create figures |
| **Objects** | Find figures, worlds and events |
| **Reference** | Search for classes, methods and properties such as `move` |
| **History** | Find and restore an earlier version of the project |
| **Editor** | Change your Python code |
| **World** and **Console** | See the world, `print` output and errors |

## When something goes wrong

- Read the card under the marked line. The **Console** also lets you jump
  to that line. See [Reading error messages](errors.md) for worked examples.
- Use **Back to the last version that ran** to recover a working version.
- Use **Copy report** in the **Console** to share the start file, versions and
  output with your teacher.
- If Python gets stuck, stop the program or choose **Restart Python**.

## Experiment with a paused world

Switch from **Program** to **Experiment** before running. The world starts
paused. Choose **Step** to run one frame or **Continue** to let it run.
**Pause** stops the world again.

While paused, click a figure to inspect it or right-click inside the world to
add a figure or call a method. Use **Save the world …** to turn the starting
arrangement into Python code for `on_setup`. Experiment mode requires
miniworlds 4.4.0.15 or newer.

## Save and hand in your work

The standalone editor normally saves your project in this browser on this
device. **Download ZIP** saves a copy that you can import on another computer.
If the editor shows **Storage: memory only**, download the ZIP before closing
the tab.

**Check project …** checks the start file, paths to images and sounds,
and Python file encoding. If your classroom activity shows **Hand in**, use
that button to submit the project.

## Prepare a lesson

Teachers can open a prepared template or project from a link. The
[editor documentation on project links and embedding](https://github.com/asbl/miniworlds-editor/blob/main/docs/embed.md)
covers the link parameters and the optional submission button.

## Browser compatibility

Additional Python packages need to support the browser runtime. If a
dependency is unavailable, you can [run miniworlds locally](first_world.md#project-setup).
