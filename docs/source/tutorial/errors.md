# Reading error messages

An error message looks long and unfriendly, but it is short once you know how
to read it: Python says **where** it stopped and **what** it did not
understand.

```text
Traceback (most recent call last):
  File "/project/main.py", line 7, in <module>
    player.mov(3)
    ^^^^^^^^^^
AttributeError: 'Actor' object has no attribute 'mov'. Did you mean: 'move'?
```

Read it from the bottom up:

1. The **last line** names the error. Here: `AttributeError`, something about
   an attribute.
2. The line above it is the code that failed — `player.mov(3)` — with a marker
   under the part Python complains about.
3. The lines above that lead you to the file and line number.

The editor shows the same message with a sentence in plain words next to it.
This page is the long version: what each kind of error means and what usually
helps.

{#error-name}

## A word is not known

```text
NameError: name 'playr' is not defined. Did you mean: 'player'?
```

The name does not exist — usually a typo in a word you used before, or the
line that creates the name never ran. If Python suggests a name, it is often
right.

An `UnboundLocalError` with the same shape means: the name exists, but **in
this function** nothing was assigned to it before it was read. The assignment
in the function makes the name local for the whole function; put it before the
first line that reads it.

{#error-attribute}

## An object has no such attribute

```text
AttributeError: 'Actor' object has no attribute 'mov'. Did you mean: 'move'?
```

You called or read something that the object does not have: a typo in the
method name, a misspelled property, or the wrong object. Look up the correct
name in the [API reference](../api/actor.md) or use the tab completion in the
editor.

If the message says `'NoneType' object has no attribute …`, the object is
**None** — the thing you wanted is missing, for example because a `find_*`
call found nothing, or a function returned nothing and you kept its result.

{#error-self}

## A method without `self`

```text
TypeError: Actor.__init__() missing 1 required positional argument: 'self'
```

Here the method was called on the **class**, not on an object: `Actor.move(2)`
instead of `player.move(2)`. Every method of a class needs an instance in
front of the dot. A related case: a method inside the class is missing `self`
in its parameter list, or a `def` was accidentally indented into the class and
is now a method instead of a function.

{#error-indent}

## Indentation

```text
IndentationError: expected an indented block after 'if' statement on line 4
IndentationError: unexpected indent
```

After a colon the next line has to be indented — four spaces, everywhere the
same amount. The first message means the block is missing, the second one means
a line is further right than the lines around it. Mixed spaces and tabs count
as an indentation error as well; the editor converts tabs to four spaces.

{#error-syntax}

## Python does not understand the line

```text
SyntaxError: invalid syntax
```

Something in the line breaks Python's rules; the marker points at the place.
Check the line and the line **before** it:

* a colon missing at the end of the line (after `if`, `else`, `for`, `while`,
  `def`, `class`),
* a bracket that is opened but never closed, or the wrong kind of bracket,
* a quotation mark that is opened but never closed,
* a comma missing between two values,
* `=` where `==` belongs: `=` assigns, `==` compares.

{#error-type}

## Wrong type, wrong number of arguments

```text
TypeError: can only concatenate str (not "int") to str
TypeError: unsupported operand type(s) for +: 'int' and 'str'
TypeError: move() takes 2 positional arguments but 3 were given
```

The value has the wrong type for what you do with it. Text and numbers do not
mix: use `str(number)` to put a number into text, `int(text)` to read a number
from a text. A colour is a tuple `(255, 0, 0)`, a position too.

The second shape of this error is about the **call**: you gave more arguments
than the method has parameters. Look at the signature in the API reference; for
methods of a class, `self` is already taken care of.

{#error-index}

## Outside the list

```text
IndexError: list index out of range
```

The position does not exist. Counting starts at `0`, so a list with three
elements has the positions `0`, `1`, `2` — the last one is `len(list) - 1`.
The most common cause is an empty list, or a loop that runs one step too far
(`for i in range(len(list) + 1)`).

{#error-key}

## The key is missing

```text
KeyError: 'rot'
```

A dictionary has no entry with this key — a typo, or the key was never stored.
Check first instead of guessing:

```python
if "rot" in farben:
    print(farben["rot"])
```

{#error-zero}

## Dividing by zero

```text
ZeroDivisionError: division by zero
```

The divisor is `0`. This rarely happens with a number you typed, but often with
a value you calculated: a counter that is still `0`, a length, a difference.
Guard the calculation:

```python
if anzahl > 0:
    mittelwert = summe / anzahl
```

{#error-value}

## A text that is not a number

```text
ValueError: invalid literal for int() with base 10: 'drei'
```

`int()` and `float()` need a text that really is a number. `"3"` works, `"3.5"`
does not work for `int` — and text with a unit, a comma or a letter does not
work at all. Strip what is not a number before converting; `input()` always
returns text, never a number.

{#error-import}

## A module is not there

```text
ModuleNotFoundError: No module named 'miniworld'
```

The name of the module is wrong — the package is called `miniworlds`, and it is
imported as a whole:

```python
import miniworlds
```

In the browser editor only the modules that belong to miniworlds are installed.
Anything else has to come from the standard library (`random`, `math`, `time`,
…), which is available without an installation.

{#error-file}

## A file is not there

```text
FileNotFoundError: [Errno 2] No such file or directory: 'images/player.png'
```

The path starts at the project folder, not at your computer, and capital
letters count: `Player.png` is a different file than `player.png`. Images belong
in the folder `images`, sounds in `sounds`. Look in the file tree of the editor
for the exact spelling.

A `UnicodeDecodeError` with the same shape means: the file exists, but it is not
text — an image, for example. Check which file your code wanted to read.

{#error-input}

## The program waits for input that never comes

```text
EOFError: EOF when reading a line
```

The program called `input()`, but no input was left. In the browser editor the
console asks for the line; if the program runs from a file or from a test, the
answer has to be given in advance.

{#error-recursion}

## A function that never stops calling itself

```text
RecursionError: maximum recursion depth exceeded
```

A function calls itself again and again. The condition that should end the
recursion is missing or never becomes true — often a counter that is not
increased, or a case that is never reached.

{#error-number}

## A number that is too large

```text
OverflowError: int too large to convert to float
```

The number does not fit, for example a huge power like `10 ** 10 ** 10`, or a
conversion to a floating point number that is out of range. Use smaller values,
or ask yourself whether the number should be that large at all.

{#error-assert}

## An `assert` that does not hold

```text
AssertionError
```

The condition in an `assert` line was false. That is a check you (or an example)
built in on purpose: look at the values in that line. If no `assert` appears in
your code, it comes from an example or a test that the program uses.

## When nothing helps

1. Read the **last line** once more, slowly. It names the kind of error.
2. Look at the line the traceback points to — and at the line before it.
3. Print what you are unsure about: `print(spieler, spieler.position)`.
4. Change **one** thing, then run again.
5. Ask with the whole message: in the editor, "Copy report" puts versions,
   program and console into one text you can paste into a mail or a chat.

More about working in the browser editor:
[First steps in the browser editor](browser_editor.md).
