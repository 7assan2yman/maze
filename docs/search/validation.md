# Search Endpoint Validation

Follow the walkthrough alongside [maze/search/validation.py](../../maze/search/validation.py).

## Overview

`validate_search_endpoints()` checks the conditions every search needs before
it puts the start into its frontier. The input must be a `Maze` instance, and
the maze's start and goal must both identify valid walkable cells. BFS, DFS,
and UCS call the function directly. Greedy Best-First and A* reach it through
their shared engine.

This check looks at the two endpoint cells. A pair of valid endpoints can
still lie in disconnected regions, which the search handles by reporting an
unsuccessful result after exploration. The timing wrapper includes validation
as part of the algorithm call. [Search result](result.md) · [Execution timing](timing.md)

## Imports and Dependencies

The module imports `Maze` from `maze.maze`. It uses the class both as a
parameter annotation and for the runtime type check. `Maze` supplies `start`
and `goal` as properties and validates coordinate shape and bounds through
`get_cell()`. The helper adds the requirement that the looked-up cells be
walkable. [Maze](../core/maze.md)

## Line-by-Line Explanation

### Lines 1–3 · Module docstring and model import

```python
"""Pre-search validation for maze endpoints."""

from maze.maze import Maze
```

The opening string is the module docstring. The `from ... import ...`
statement binds the model class directly for use in the function.

### Lines 6–9 · Declare the check and require a maze instance

```python
def validate_search_endpoints(maze: Maze) -> None:
    """Require valid, walkable start and goal cells."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze instance")
```

The function takes one required argument. The `Maze` annotation describes
its expected type, and `-> None` describes a routine with no value to
return on success. `isinstance()` accepts instances of the model class
and its subclasses. If the check fails, `raise TypeError` ends the call
before accessing any endpoint attributes.

### Lines 11–13 · Inspect the start and goal cells in order

```python
for name, position in (("start", maze.start), ("goal", maze.goal)):
    if maze.get_cell(position).is_wall:
        raise ValueError(f"{name} position cannot be a wall")
```

The tuple holds the names and current position values. The loop unpacks
each pair into `name` and `position`, processing the start before the goal.
`maze.get_cell(position)` calls the model's coordinate validator. A malformed
position, including a Boolean coordinate component, raises `TypeError`.
A well-formed coordinate outside the grid raises `IndexError`. Both errors
propagate from the maze lookup.
[Coordinate validation](../../maze/maze.py#L48-L67)

Once the lookup succeeds, `.is_wall` tests the cell's wall flag. For a
wall, `ValueError` reports the relevant endpoint name through the f-string.
If the loop completes, Python returns `None` implicitly. At that point both
lookups succeeded and both endpoint cells were walkable. The function only
reads the maze.

## Practical Examples

### Accept weighted and relocated endpoints

```python
from maze.maze import Maze
from maze.search.validation import validate_search_endpoints

maze = Maze(3, 4)
maze.set_endpoints((0, 1), (2, 2))
maze.set_cost(maze.start, 5)
maze.set_cost(maze.goal, 9)

assert validate_search_endpoints(maze) is None
assert (maze.start, maze.goal) == ((0, 1), (2, 2))
```

Both endpoint cells are valid and walkable. Their costs are independent of
this validation.

### Accept valid endpoints even when the goal is unreachable

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.validation import validate_search_endpoints

maze = Maze(2, 2)
maze.set_wall((0, 1))
maze.set_wall((1, 0))

assert validate_search_endpoints(maze) is None
assert BreadthFirstSearch().search(maze).found is False
```

The two walls isolate the start. The validator accepts both endpoint cells.
BFS explores the start, finds its frontier empty, and reports failure.

### Reject an invalid input and a walled endpoint

```python
from maze.cell import Cell
from maze.maze import Maze
from maze.search.validation import validate_search_endpoints

try:
    validate_search_endpoints("maze")
except TypeError as error:
    print(error)

maze = Maze(2, 2)
row, column = maze.goal
maze.grid[row][column] = Cell(is_wall=True)
try:
    validate_search_endpoints(maze)
except ValueError as error:
    print(error)
```

The string fails the input check. The second example installs a wall
directly in the grid to reproduce an invalid state. The public `set_wall()`
method already guards against placing walls on endpoints.

```text
maze must be a Maze instance
goal position cannot be a wall
```

## Edge Cases

| Input or state | Behavior |
| --- | --- |
| Argument is outside the `Maze` type | Raises `TypeError` before reading properties. |
| Endpoint is a list, wrong-length tuple, or has a non-integer or Boolean component | `Maze.get_cell()` raises `TypeError`. |
| Endpoint is a well-formed coordinate outside the maze | `Maze.get_cell()` raises `IndexError`, including for negative coordinates. |
| Start or goal is a wall | Raises `ValueError` identifying the offending endpoint. A failing start check stops validation before the goal cell is inspected. |
| Start equals goal | Allowed when the shared cell is valid and walkable. |
| Endpoints are walkable but disconnected | Validation succeeds. The outcome is determined by the search. |

The tests cover relocation, weighted endpoints, coincident endpoints, and
invalid internal endpoint states, and verify that validation preserves the
maze state. [Endpoint validation tests](../../tests/test_search_validation.py)

## Design Decisions

The maze already knows how to validate a position and retrieve its cell.
Delegating to `get_cell()` makes endpoint checks use the same coordinate
rules as movement. The shared helper then gives every strategy the same
walkability precondition and endpoint-specific errors. The checks happen
before the algorithms use the start as a queue entry, stack frame, or
heap entry. [BFS](../bfs.md) · [DFS](../dfs.md) · [UCS](../ucs.md) ·
[Shared Best-First engine](../best_first.md)

With the standard maze, validation takes `O(1)` time and auxiliary space.
It performs at most two cell lookups, each using a fixed-size coordinate
and two list indices. Establishing a route still requires exploration.

## Key Takeaways

The helper establishes that both endpoints of the supplied maze are
valid, walkable cells. It returns `None` on success or raises a specific
input error. The search determines whether those cells are connected.
