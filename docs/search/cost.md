# Path Cost Calculation

Follow the walkthrough alongside [maze/search/cost.py](../../maze/search/cost.py).

## Overview

`calculate_path_cost()` checks a sequence of maze coordinates and totals the movement
cost along it. The sequence must contain at least one walkable cell, and consecutive
coordinates must be legal neighbors. Each move charges the cost of entering its
destination. The initial position is validated and contributes zero because no
move enters it at the beginning of the path.

All five searches use this helper after reconstructing a successful path. BFS and
DFS calculate the path cost at that point. UCS and the shared Best-First engine
also accumulate costs during search and use the helper's total to check the
selected goal entry. The total goes into `SearchStatistics.path_cost`. The path
renderer also calls the helper to check a nonempty path before drawing it and
separately requires it to run between the maze's endpoints.
[Path reconstruction](path.md) · [Search statistics](statistics.md) ·
[Path renderer](../../maze/gui/renderer.py#L82-L105)

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `Coordinate` | Alias for the two-integer `(row, column)` tuple used for every position in the path and the saved previous position. [Coordinates](../core/coordinates.md) |
| `Maze` | Supplies the runtime input type, coordinate and wall lookups through `get_cell()`, and legal step costs through `get_movement_cost()`. [Maze](../core/maze.md) |

The module relies on `Maze` for the rules governing individual moves. It selects
the moves in sequence and accumulates their costs in one place for all callers.

## Line-by-Line Explanation

### Lines 1–4 · Module docstring and imports

```python
"""Calculate movement costs for maze paths."""

from maze.coordinates import Coordinate
from maze.maze import Maze
```

The first string describes the module. Each `from ... import ...` statement
binds one name directly. `Coordinate` describes position values in the function
signature and `Maze` is also used by its explicit type check.

### Lines 7–8 · Declare the path and result types

```python
def calculate_path_cost(maze: Maze, path: tuple[Coordinate, ...]) -> int:
    """Sum legal move costs without charging for the initial position."""
```

Both arguments are required. In `tuple[Coordinate, ...]` the ellipsis means a
tuple of any length whose items are coordinates. A one-cell path is written
`((r, c),)`, where the trailing comma makes the outer tuple contain one item.
`-> int` describes the returned total. The function docstring states the entry-cost
rule. The annotations describe the expected input, while the following checks
enforce the runtime requirements.

### Lines 9–14 · Reject invalid containers and an empty path

```python
if not isinstance(maze, Maze):
    raise TypeError("maze must be a Maze instance")
if not isinstance(path, tuple):
    raise TypeError("path must be a tuple")
if not path:
    raise ValueError("path must be nonempty")
```

`isinstance()` checks the runtime type, accepting instances of `Maze` or its
subclasses. An invalid maze raises `TypeError` before any path checks. The second
condition requires a tuple, so a list of otherwise valid coordinates still raises
`TypeError`. Finally, an empty tuple is falsey. `if not path` rejects it with
`ValueError` because a route to measure needs an initial position. Each `raise`
ends the call immediately.

### Lines 16–20 · Start with zero cost and validate each cell

```python
total = 0
previous: Coordinate | None = None
for position in path:
    if maze.get_cell(position).is_wall:
        raise ValueError(f"path cannot contain a wall at {position}")
```

`total` is the running integer sum. The union annotation for `previous` allows
either a coordinate or `None`, the marker that no earlier position has been
processed. The loop iterates in tuple order. `maze.get_cell(position)` validates
the coordinate's tuple shape, integer components, and bounds. It can raise
`TypeError` or `IndexError` before the `is_wall` check. A wall raises `ValueError`
with the coordinate interpolated into the message by the f-string.

This check applies to every occurrence, including the first coordinate and
the sole coordinate of a one-cell path.

### Lines 21–23 · Add the cost of a move and advance the cursor

```python
if previous is not None:
    total += maze.get_movement_cost(previous, position)
previous = position
```

`is not None` checks whether an earlier coordinate exists. The first iteration
skips the addition. On later iterations `get_movement_cost()` checks that the
destination is a legal neighbor of the source and returns the destination cell's
weight. An illegal transition raises `ValueError`, for example for a diagonal
step, a jump over a cell, or a step from a position to itself. `+=` adds the move's
price to `total`. [Movement rules](../../maze/maze.py#L127-L136)

The assignment to `previous` is outside the condition. It makes the current
position the source of the next step, including after the first iteration. Each
adjacent pair is charged independently. Revisiting a cell after leaving it is
valid and charges its cost again. Re-entering the initial position follows that
same rule.

### Line 25 · Return the completed sum

```python
return total
```

After the loop, `total` is the sum of the entry costs of the second and subsequent
coordinates. A one-coordinate path returns zero. `return` passes the integer to
the caller. The function only updates local variables and reads the maze and path.

## Practical Examples

### Compare path length and cost

```python
from maze.maze import Maze
from maze.search.cost import calculate_path_cost

maze = Maze(2, 3)
path = ((0, 0), (0, 1), (0, 2), (1, 2))
assert len(path) - 1 == 3
assert calculate_path_cost(maze, path) == 3

maze.set_cost(maze.start, 9)
maze.set_cost((0, 1), 5)
maze.set_cost(maze.goal, 4)
assert len(path) - 1 == 3
assert calculate_path_cost(maze, path) == 10
assert calculate_path_cost(maze, (maze.start,)) == 0
```

Length counts moves. The unweighted route has three unit-cost moves. The weighted
route still has three moves, now costing `5 + 1 + 4 = 10`. The weighted start adds
zero to both the weighted route and the one-cell path.

### Revisit a cell along legal moves

```python
from maze.maze import Maze
from maze.search.cost import calculate_path_cost

maze = Maze(1, 2)
maze.set_cost((0, 0), 9)
maze.set_cost((0, 1), 5)

walk = ((0, 0), (0, 1), (0, 0), (0, 1))
assert calculate_path_cost(maze, walk) == 19
assert calculate_path_cost(maze, ((0, 1), (0, 0))) == 9
```

The first walk pays `5 + 9 + 5`. The second starts at the right-hand cell and
pays the left-hand cell's cost on entry. An immediate repetition such as
`((0, 0), (0, 0))` would ask for an illegal same-cell move.

### Reject an invalid transition

```python
from maze.maze import Maze
from maze.search.cost import calculate_path_cost

try:
    calculate_path_cost(Maze(2, 2), ((0, 0), (1, 1)))
except ValueError as error:
    print(error)
```

Both coordinates are walkable in the open grid. The diagonal is illegal, so the
example prints `destination is not a valid neighbor of source`.

## Edge Cases

| Input | Behavior |
| --- | --- |
| Wrong maze or path container type | Raises `TypeError`. |
| Empty path `()` | Raises `ValueError`. This is the path representation for an unsuccessful search result. |
| Malformed coordinate, such as `[0, 0]` or `(True, 0)` | The maze lookup raises `TypeError`. |
| Negative or out-of-bounds position | The maze lookup raises `IndexError`. |
| Wall anywhere in the tuple | Raises `ValueError` before pricing a move into that cell. This includes a wall in a one-cell path. |
| Single walkable cell, anywhere in the maze | Returns zero, even when the cell has a weight greater than 1. |
| Legal partial walk | Returns its cost. Either end of the walk may be a non-endpoint cell. |
| Repeated cell later in a legal walk | Charges every re-entry. Adjacent duplicate coordinates fail the legal-move check. |

The tests exercise those cases and verify that large integer costs are preserved.
[Path cost tests](../../tests/test_search_cost.py)

## Design Decisions

The helper uses the same movement rule that `Maze` exposes to the search algorithms.
That keeps the reported cost tied to the grid's step costs for every strategy. A
successful path from [BFS](../bfs.md) or [DFS](../dfs.md) is priced after the route
has been chosen. [UCS](../ucs.md) and the engine shared by [Greedy Best-First and A*](../best_first.md)
compare the recomputed total with the accumulated cost they recorded for the goal
and raise an internal error on a mismatch.

The cost helper accepts any legal walk. The search chooses the start-to-goal path,
and `SearchResult` packages it. This separation also makes it possible to measure
a portion of a path using the same rules. [Search result](result.md)

### Complexity

Let `k` be the number of coordinates in a valid path. Time is `Θ(k)` and auxiliary
space is `O(1)` under the usual unit-cost integer assumption. Each iteration does a
cell lookup and, after the first, a movement lookup. Each neighbor check in the
standard maze examines at most four directions. The helper retains only the sum
and current and previous positions. An invalid path can raise before the scan ends.

## Key Takeaways

Path length counts steps. Path cost sums destination weights for those steps,
including repeat entries. The initial position is checked and contributes zero,
and the maze decides whether each transition is legal.
