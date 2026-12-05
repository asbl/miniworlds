# First steps in the browser editor

You do not need to install anything to write your first world.
**miniworlds-editor** is a web app that runs Python and miniworlds in the
browser:

<https://editor.opencoding.de/>

No detours: [start the crab template](https://editor.opencoding.de/?template=krabbe&lang=en)
puts a finished little game in front of you — play it, change it, and watch
what the code does.

```{note}
The editor is a separate project with its own documentation
([asbl/miniworlds-editor](https://github.com/asbl/miniworlds-editor)). This page
only describes how you work with miniworlds inside it. The programs are the same
as in the rest of this manual.
```

## Choose how to start

When you open the editor for the first time, a card asks what you want to
start with:

* **My own world** – a small example with one figure that moves, ready to
  change.
* **Import project …** – bring your own program along: a folder, a ZIP file,
  or single Python files.
* **Start with a teacher code** – enter the code you got from your teacher.
* **Templates** – finished small games you can play first and then change, for
  example a crab, a snake, Pong or a collector game.

The first start takes a moment: the editor loads Python, then miniworlds. After
that, the editor and the engine are cached, so starting the next program is
fast.

```{tip}
Some browsers cannot store projects permanently. If the editor says
**Storage: memory only**, download your project as a ZIP file before you close
the tab.
```

## The screen

| Area | What it is for |
| --- | --- |
| **Files** (left) | your project files, `main.py` and everything else |
| **Classes** | a diagram of your classes; create figures and link images here |
| **Objects** | your figures and worlds, with "React to …" for events |
| **Reference** | miniworlds methods and properties, with search |
| **History** | earlier versions of your project, one click away |
| **Editor** (middle) | your Python code |
| **World** (right) | the running world, above the **Console** |

The world has a switch between two modes: **Program** runs your program like a
normal script, **Experiment** starts it paused so you can try things out step by
step.

## Write and run

Write your program in `main.py` and press **Run**:

```python
from miniworlds import World, Actor

world = World()
player = Actor((100, 100))

@player.register
def act(self):
    self.move()

world.run()
```

**Stop** ends the program, **Restart Python** loads the runtime from scratch
when something got stuck. If your project has no `main.py`, the editor asks
which file should start and explains why it suggests a certain file.

## When something goes wrong

Errors are explained where they happen, not only printed. Under the marked line
you get a card that says what Python means in plain words, for example that a
name is unknown, that `self` is missing in a method, or that a value is `None`
where an object was expected.

* **Fix: “wrong” → “right”** suggests a correction for typos.
* **Back to the last version that ran** returns to the last state that worked.
* The **Console** shows your `print` output and every error; each error has a
  link that jumps to the line.
* **Copy report** copies versions, file list, start file and console as text,
  ready to send to your teacher.
* The hint under an error links to the manual, where the same message is
  explained in full: [Reading error messages](errors.md).

## Look things up without leaving the editor

The **Reference** tab lists the classes and their members, with search (for
example `turn` or `move`). Click an entry to read its description; **Add**
inserts the call at the cursor. While you type, the editor shows the expected
parameters, and hovering over a name shows its documentation.

These helpers, the class diagram and the experiment mode need miniworlds
4.4.0.15 or newer. With an older version the program still runs, but without
these panels.

## Experiment: try things out without restarting

In **Experiment** mode the world starts paused and the program keeps running:

* **Step** executes one frame, **Continue** lets the world run, **Pause** stops
  it again.
* **Speed** changes the pace, **Reset** starts over with the remembered start
  setup.
* Click a figure to see its values; right-click the world to create a new figure
  or to call a method of an existing one.
* **Save the world …** turns the current figures into Python code for
  `on_setup`, so a world you built by clicking becomes part of your program.

## Save, check, take it with you

Your project is stored automatically, but only in this browser on this device.
**Download ZIP** gives you a file you can keep, hand in, or open on another
computer. **Check project** looks for typical problems before you hand in: a
missing start file, image or sound paths that do not match the files, and Python
files in an old encoding where umlauts break.

## In class

If your teacher opens the editor inside a learning platform (for example
Moodle), you will see a **Hand in** button; it hands in all files of your
project. Saving projects in class and administering them is an optional
service, separate from the editor.

Links from a course page open a prepared project or template, so you start at
the right place instead of at the empty editor. The address says what to open:

| Link | Opens |
| --- | --- |
| `?template=krabbe` | a template that comes with the editor |
| `?zip=https://…/project.zip` | a project ZIP from any web address |
| `&name=My Project` | the name of the new project |
| `&lang=de` | the language of the editor (`de` or `en`) |

The templates are `krabbe`, `sammler`, `pong`, `weltraum`, `huepfer` and
`schlange`. Example: `https://editor.opencoding.de/?template=pong&lang=en`. The
same link opens the same project again instead of making a copy, so a course
page can point to one task for weeks.

## Limits

* Only packages that the browser runtime provides can be installed; packages
  with compiled C extensions usually are not available.
* Sound is not played in the browser. Your program keeps running, but without
  audio.
* A very large world runs more slowly in the browser than on your computer.

## Where to continue

* [Concepts and first steps](../concepts/concept_imports.md) – imports, loops,
  functions, `self`
* [Drawing with miniworlds](../processing/01_first_steps_drawing.md) – shapes,
  colours, movement
* [Guides](../patterns/01_drag_and_drop.md) – drag and drop, scrolling, game
  over, levels
* [API reference: World](../api/world.md) and [Actor](../api/actor.md) – every
  property and method
