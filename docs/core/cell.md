# Cell

Follow the walkthrough alongside [maze/cell.py](../../maze/cell.py).

## Overview

A `Cell` stores two values for one location in the maze. `is_wall` determines whether
the location can be used in a move. `cost` is the price of entering the location on
a legal move. An ordinary walkable cell costs 1 to enter. A weighted walkable cell
costs more than 1 and is still eligible to be a neighbor. A wall retains its cost
field, but the maze excludes it from legal moves.

`Maze` fills its grid with default cells and replaces individual cells when it changes
a wall or a cost. The generator builds on those same operations. Search algorithms
read the legal moves through the maze and use its movement-cost query when they need
to price a step. [Maze](maze.md) · [Maze generation](generation.md)

## Imports and Dependencies

Line 3 imports `dataclass` from Python's standard-library `dataclasses` module. The
decorator reads the annotated fields and supplies the initializer, representation,
and value-comparison methods. `Cell` defines its validation through the initialization
hook described below. The module has no project-local imports.

## Line-by-Line Code Explanation

### Lines 1–3 · Module docstring and decorator import

```python
"""Properties of a single maze cell."""

from dataclasses import dataclass
```

The first string becomes the module's docstring and describes its scope. The
`from ... import ...` statement binds `dataclass` by name so the class definition can
use it as a decorator.

### Lines 6–8 · Define a frozen, slotted dataclass

```python
@dataclass(frozen=True, slots=True)
class Cell:
    """A wall flag and the positive cost of entering the cell."""
```

`class Cell:` defines the type used for each position in the grid. The first string in
the body is its class docstring. The `@` syntax applies the configured decorator to
the class when the module is imported.

- The generated initializer accepts the declared fields in order or by keyword.
  It assigns the values and then calls `__post_init__()`. The decorator also supplies
  a field-based `repr`, equality for two cells of the same class, and a hash for this
  frozen value type.
- `frozen=True` guards field assignment and deletion on an existing cell.
  Ordinary attempts to change a field raise `FrozenInstanceError`. The generated
  initializer can still set the fields when constructing the object.
- `slots=True` gives each ordinary `Cell` instance slots for its two fields, so it
  has no per-instance attribute dictionary. This keeps the storage for an object
  that occurs at every grid position limited to its declared fields.

Freezing is shallow. It guards ordinary attribute operations, while low-level access
such as `object.__setattr__()` can bypass the guard. In this class the stored values
are Booleans and integers, which are themselves immutable. The containing maze grid
is mutable and can replace a reference to a cell.

### Lines 10–11 · Declare the two fields and their defaults

```python
is_wall: bool = False
cost: int = 1
```

The annotations name the expected types and tell the dataclass decorator which names
are fields. The right-hand sides supply defaults. `Cell()` therefore produces
`Cell(is_wall=False, cost=1)`. The fields are independent, so `Cell(is_wall=True, cost=7)`
is a valid value for a wall. Its stored cost can matter later if the maze removes that
wall. The annotations describe valid input, and the next method enforces it at runtime.

### Lines 13–19 · Validate the initialized fields

```python
def __post_init__(self) -> None:
    if not isinstance(self.is_wall, bool):
        raise TypeError("is_wall must be a boolean")
    if isinstance(self.cost, bool) or not isinstance(self.cost, int):
        raise TypeError("cost must be an integer")
    if self.cost <= 0:
        raise ValueError("cost must be positive")
```

- **Line 13.** The dataclass calls this method on the new instance after setting its
  fields. `self` is that instance. The `-> None` annotation describes a hook that
  validates state and falls through without returning a value.
- **Lines 14–15.** `isinstance(value, type)` checks the actual runtime type.
  `not` reverses the test, so the method raises `TypeError` for values such as `1` or
  `"yes"` even if they would be truthy in an `if` condition. This keeps the wall flag
  a genuine Boolean.
- **Lines 16–17.** In Python, `bool` is a subclass of `int`. The first test rejects
  `True` and `False` explicitly. The second rejects other non-integers, including
  strings and floats. `or` short-circuits when the Boolean test is true.
- **Lines 18–19.** A value that passed the type checks must also be greater than zero.
  `ValueError` identifies an integer outside the permitted range. The rule keeps
  movement prices in whole units and gives each legal step a cost of at least one.
  A* can therefore use the number of cardinal steps between two coordinates as a
  lower bound on their movement cost. [Uniform-Cost Search](../ucs.md) · [A*](../astar.md)

`raise` interrupts construction and propagates the exception to the caller. There is
no coercion or assignment in the hook, so a successful construction keeps the supplied
values exactly as validated.

## Practical Examples

### Construct a regular cell, a weighted cell, and a wall

```python
from maze.cell import Cell

ordinary = Cell()
weighted = Cell(cost=5)
wall = Cell(is_wall=True, cost=7)

assert (ordinary.is_wall, ordinary.cost) == (False, 1)
assert (weighted.is_wall, weighted.cost) == (False, 5)
assert (wall.is_wall, wall.cost) == (True, 7)
assert weighted == Cell(False, 5)
```

The assertions pass. The last one demonstrates both the generated positional
initializer and value equality between two independently constructed cells.

### Observe the constructor errors

```python
from maze.cell import Cell

try:
    Cell(is_wall=1)
except TypeError as error:
    print(error)

for invalid_cost in (True, 2.0, 0, -5):
    try:
        Cell(cost=invalid_cost)
    except (TypeError, ValueError) as error:
        print(type(error).__name__, str(error))
```

```text
is_wall must be a boolean
TypeError cost must be an integer
TypeError cost must be an integer
ValueError cost must be positive
ValueError cost must be positive
```

### Replace a cell through the maze

```python
from dataclasses import FrozenInstanceError

from maze.maze import Maze

maze = Maze(1, 2)
original = maze.get_cell((0, 1))

try:
    original.cost = 5
except FrozenInstanceError:
    print("Cell fields are read-only")

maze.set_cost((0, 1), 5)
assert original.cost == 1
assert maze.get_cell((0, 1)).cost == 5
```

The direct field assignment prints the message from the exception handler. The maze
then stores a new cell with cost 5 at that position. The old reference still points
to the original value. [Cell updates in Maze](maze.md#line-by-line-code-explanation)

## Edge Cases

| Input or operation | Behavior |
| --- | --- |
| `Cell(is_wall="yes")` or `Cell(is_wall=None)` | Raises `TypeError` because the wall flag must be Boolean. |
| `Cell(cost=True)`, `Cell(cost=5.0)`, or `Cell(cost="5")` | Raises `TypeError`. The constructor requires a non-Boolean integer. |
| `Cell(cost=0)` or `Cell(is_wall=True, cost=-1)` | Raises `ValueError`. The cost range applies to walls as well as walkable cells. |
| `Cell(cost=100)` | Succeeds. The model accepts positive integers above the generator's default maximum. |
| Assigning an existing cell's `is_wall` or `cost` | Raises `FrozenInstanceError`. |

Construction checks the wall flag before the cost, so an invalid flag is the error
reported when both fields are invalid. [Cell tests](../../tests/test_cell.py)

## Design Decisions

Keeping walkability and cost in separate fields gives the maze two independent
operations. Adding or removing a wall preserves its stored cost, and repricing a
cell preserves its wall status. The maze builds both operations on replacement of
frozen values. This lets snapshots retain existing cells while later grid edits
replace entries in the live grid. [Maze snapshots and cell replacement](maze.md)

The class defines a small record with a validated constructor. Grid positions,
neighbor enumeration, and edits belong to the enclosing maze, so the same cell value
can describe any grid position.

## Key Takeaways

`Cell` is an immutable pair of a wall flag and a positive integer entry cost. The
dataclass constructs the value, `__post_init__()` rejects invalid fields, and the maze
updates the grid by replacing cells.
