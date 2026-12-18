# Coordinates and Cardinal Directions

Follow the walkthrough alongside [maze/coordinates.py](../../maze/coordinates.py).

## Overview

The module defines the project's position format and the shared order of cardinal
moves. A position is a zero-based `(row, column)` pair. The top-left location is
`(0, 0)`. Rows increase down the grid and columns increase to the right. This order
matches how `Maze` indexes its nested lists as `grid[row][column]`.

In conventional Cartesian `(x, y)` notation the horizontal axis comes first and
positive `y` usually points up. Here the vertical row index comes first and
increases downward. Walls and bounds are properties of a particular grid, so
`Maze` interprets and validates these coordinate values. The generator and the
search algorithms use the same form when they store or traverse grid positions.
[Maze](maze.md) · [Maze generation](generation.md)

## Imports and Dependencies

The module has no imports. It uses Python's built-in `tuple` and `int` types so both
the model and its consumers can depend on the same coordinate definitions without
loading a maze or constructing cells.

## Line-by-Line Code Explanation

### Lines 1–4 · State the indexing convention

```python
"""Zero-based grid coordinates use (row, column) order.

Rows increase downward, and columns increase rightward.
"""
```

This string is the module docstring. It establishes how to read the two integers.
For example, `(2, 1)` is the third row and the second column. The convention is also
what determines how each signed direction offset is interpreted.

### Line 6 · Bind the coordinate type alias

```python
Coordinate = tuple[int, int]
```

The expression in square brackets describes the element types of a built-in generic
tuple. Two explicitly listed types mean a fixed two-item tuple whose first and second
items are both integers. Assignment binds this type expression to a reusable alias
called `Coordinate`. The alias describes plain tuples for annotations on arguments and
variables. Runtime coordinate checks live in the maze.

Unpacking with `row, column = position` gives the two items names. A tuple's items
are fixed at construction. An integer pair is also hashable, which allows searches
to use coordinates in visited sets, dictionaries of parents, and cost tables.
[Breadth-First Search bookkeeping](../bfs.md)

### Lines 8–14 · Enumerate the four offsets in traversal order

```python
# Up, right, down, left.
DIRECTIONS: tuple[Coordinate, ...] = (
    (-1, 0),
    (0, 1),
    (1, 0),
    (0, -1),
)
```

The comment names the order of the offsets. In the annotation,
`tuple[Coordinate, ...]` describes an outer tuple whose items are all coordinates.
The `...` leaves its length unspecified in the type. The literal on the right
supplies exactly four entries, one per cardinal direction.

| Offset | Effect when added to `(row, column)` | Direction |
| --- | --- | --- |
| `(-1, 0)` | Subtract one from the row. | Up |
| `(0, 1)` | Add one to the column. | Right |
| `(1, 0)` | Add one to the row. | Down |
| `(0, -1)` | Subtract one from the column. | Left |

Each pair changes exactly one component by one. Both the outer tuple and the pairs
inside it are immutable. The uppercase name marks a module constant by convention.
Python still allows rebinding a module name.

`Maze.get_neighbors()` iterates through this tuple and adds each pair to the current
position. It appends only in-bounds, walkable candidates and keeps their relative
order. `Maze.move()` validates the requested offset against the same tuple and
returns the candidate only if it appears in that legal neighbor list. This makes
ordering deterministic for searches that examine neighbors in list order.
[Neighbor and movement code](maze.md#line-by-line-code-explanation)

## Practical Examples

### Move from the center of a three-by-three grid

```text
(0, 0)   (0, 1)   (0, 2)
(1, 0)   (1, 1)   (1, 2)
(2, 0)   (2, 1)   (2, 2)
```

```python
from maze.coordinates import Coordinate, DIRECTIONS
from maze.maze import Maze

maze = Maze(3, 3)
center: Coordinate = (1, 1)
row, column = center

destinations = [(row + dr, column + dc) for dr, dc in DIRECTIONS]
assert destinations == [(0, 1), (1, 2), (2, 1), (1, 0)]
assert maze.get_neighbors(center) == destinations
assert [maze.move(center, offset) for offset in DIRECTIONS] == destinations
```

The list follows up, right, down, left. For example, adding `(-1, 0)` to `(1, 1)`
produces `(0, 1)`. All four resulting positions are legal on the open grid.

### Apply the same offsets at a corner

```python
from maze.maze import Maze

maze = Maze(3, 3)
maze.set_wall((0, 1))
assert maze.get_neighbors((0, 0)) == [(1, 0)]
assert maze.move((0, 0), (-1, 0)) is None
assert maze.move((0, 0), (0, 1)) is None
assert maze.move((0, 0), (1, 0)) == (1, 0)
```

Up and left lead out of bounds. Right leads to the wall, which leaves down as
the only legal neighbor. `None` represents a recognized move that is blocked.

## Edge Cases

- A pair can describe a coordinate outside a particular maze. For instance,
  passing `(-1, 0)` as a position to `Maze.get_cell()` raises `IndexError`. Passing
  the same tuple as a direction identifies an up move.
- The maze requires a tuple of exactly two integers and rejects Boolean components.
  Passing `[1, 1]` or `(True, 1)` as a position raises `TypeError`.
- `(1, 1)` can be a legal grid position. As a direction it describes a diagonal,
  so `Maze.move()` rejects it with `ValueError`. The stationary pair `(0, 0)` and
  two-step offsets also fall outside the direction tuple.
- The list can contain fewer than four neighbors. A wall as the source or a
  one-cell maze produces an empty list. On a single-row or single-column maze,
  the same bounds checks exclude the moves along the missing axis.

The tests check the alias's two integer arguments, the order of directions, and
the one-unit change in each offset. [Coordinate tests](../../tests/test_coordinates.py)

## Design Decisions

Using a pair of indices lets the maze unpack a position and index the grid directly.
Using the same pair shape for an offset makes coordinate-wise addition sufficient to
apply a direction. Keeping the ordered offsets in one tuple ensures that the allowed
directions and the order used to enumerate them agree. The direction tuple describes
the possible steps, while each maze supplies the bounds and terrain for a particular
step.

## Key Takeaways

Read positions as `(row, column)`, with the origin at the top left. Add one of the
four ordered offsets to obtain a candidate position. The maze decides whether that
candidate is a legal neighbor.
