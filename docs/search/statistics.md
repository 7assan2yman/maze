# Search Statistics

Follow the walkthrough alongside [maze/search/statistics.py](../../maze/search/statistics.py).

## Overview

`SearchStatistics` holds four values describing one run. Two count exploration
work and two describe a solution path when one exists. The algorithms compute
the values as they search and pass the record to `SearchResult`. The GUI reads
the measurements to display the outcome and can show exploration counts even
when the path fields are unavailable. Elapsed seconds come from the timing
wrapper as a separate value. [Search result](result.md) · [Execution timing](timing.md)

## Imports and Dependencies

The only import is `dataclass` from the standard-library `dataclasses` module.
It creates the initializer and field-based comparison methods for the record.
The module itself needs no maze, path, or event log. The caller supplies the
measurements.

## Line-by-Line Explanation

### Lines 1–3 · Module docstring and dataclass import

```python
"""Measurements reported by maze search algorithms."""

from dataclasses import dataclass
```

The opening string is the module docstring. The import binds `dataclass` by
name so the class definition can use it as a decorator.

### Lines 6–13 · Declare the record and its four fields

```python
@dataclass(frozen=True, slots=True)
class SearchStatistics:
    """Immutable exploration counts and optional solution metrics."""

    nodes_discovered: int = 0
    nodes_expanded: int = 0
    path_length: int | None = None
    path_cost: int | None = None
```

The `@dataclass(...)` decorator generates an initializer from the annotated
fields and their defaults. `frozen=True` guards existing fields against ordinary
reassignment or deletion. `slots=True` provides slots for the declared
fields, and equality uses their values. The class docstring identifies the
two families of measures.

| Field | How the built-in searches fill it |
| --- | --- |
| `nodes_discovered` | Number of distinct reached coordinates. BFS and DFS use `len(discovered)`. UCS and the shared Best-First engine use `len(best_cost)`. Each counts the start and can include cells still waiting for processing. |
| `nodes_expanded` | Number of times a non-goal coordinate begins neighbor processing. The counter increments alongside each `EXPANDED` event. |
| `path_length` | Number of moves on success, calculated as `len(path) - 1` for a tuple that includes both endpoints. |
| `path_cost` | Total entry cost of the moves on the returned path. The algorithms compute it using `calculate_path_cost()`. |

The defaults make `SearchStatistics()` a record with zero exploration counts
and no solution measurements. `int | None` expresses that a path metric may
be an integer or the absence marker `None`. `0` remains a real measurement.
When a built-in search starts at the goal, it reports length and cost zero.
When the search exhausts its frontier, it reports `None` for both path fields.
[Path cost](cost.md)

### Lines 15–23 · Iterate over the fields and handle absent path metrics

```python
def __post_init__(self) -> None:
    for name, value, optional in (
        ("nodes_discovered", self.nodes_discovered, False),
        ("nodes_expanded", self.nodes_expanded, False),
        ("path_length", self.path_length, True),
        ("path_cost", self.path_cost, True),
    ):
        if optional and value is None:
            continue
```

The dataclass calls this hook after initializing the fields. Each triple
provides the field's name for diagnostics, its value, and a Boolean saying
whether `None` is allowed. The `for` loop unpacks those values in field order.
The `and` condition skips numeric validation only for an optional field whose
value is the singleton `None`. `continue` immediately advances to the next field.
If a required count is `None`, it falls through to the type check.

### Lines 24–27 · Enforce nonnegative integer values

```python
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a nonnegative integer")
    if value < 0:
        raise ValueError(f"{name} must be nonnegative")
```

These tests run inside the field loop. `isinstance(value, bool)` rejects
Booleans explicitly because they also pass the integer instance test.
The second part of the `or` rejects other non-integers. `raise TypeError`
reports the field name in the message and stops construction. A numeric
value that passed the type check then needs to be at least zero. A negative
integer raises `ValueError`. This ordering distinguishes a type problem from
an invalid numeric value and lets zero pass.

### Lines 29–30 · Require the solution metrics as a pair

```python
if (self.path_length is None) != (self.path_cost is None):
    raise ValueError("path_length and path_cost must be provided together")
```

Both `is None` checks return Booleans. `!=` is true exactly when one field
is absent and the other is present. That combination raises `ValueError`.
The valid states are two nonnegative numbers or two `None` values. The
check runs after the individual field checks. The hook otherwise finishes
without returning a value or changing the fields.

## Practical Examples

### Count a search by hand

Use a two-by-two maze with the start in the upper left and the goal in the
lower right. Set the cell to the right of the start to cost 5 and the goal
to cost 3. BFS discovers the right neighbor and then the down neighbor. It
expands the right neighbor next and discovers the goal. The down neighbor
was already queued, so it is expanded before BFS selects the goal.

| Measurement | Calculation |
| --- | --- |
| Discovered | Four coordinates. The start, right neighbor, down neighbor, and goal were all reached. |
| Expanded | Three coordinates. The start, right neighbor, and down neighbor started neighbor processing. The goal ended the search. |
| Path length | Two moves. The returned path is `((0, 0), (0, 1), (1, 1))`. |
| Path cost | `5 + 3 = 8`. The two moves enter the right neighbor and the goal. |

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.dfs import DepthFirstSearch
from maze.search.statistics import SearchStatistics

maze = Maze(2, 2)
maze.set_cost((0, 1), 5)
maze.set_cost(maze.goal, 3)

bfs = BreadthFirstSearch().search(maze)
dfs = DepthFirstSearch().search(maze)
assert bfs.path == dfs.path == ((0, 0), (0, 1), (1, 1))
assert bfs.statistics == SearchStatistics(4, 3, 2, 8)
assert dfs.statistics == SearchStatistics(3, 2, 2, 8)
```

In this example DFS reaches the goal on the first branch, leaving the down
neighbor undiscovered. The two results describe the same path with different
amounts of recorded exploration. [Search events](events.md)

### Preserve the exploration counts on failure

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.statistics import SearchStatistics

maze = Maze(2, 2)
maze.set_wall((0, 1))
maze.set_wall((1, 0))
failed = BreadthFirstSearch().search(maze)

assert failed.found is False
assert failed.path == ()
assert failed.statistics == SearchStatistics(1, 1, None, None)
```

The start was discovered and expanded. It had no neighbors, so no path length
or path cost is available.

## Edge Cases

- `None` in either exploration count raises `TypeError`. Booleans, floats, and
  strings raise `TypeError` in any numeric field. Negative integers raise
  `ValueError`.
- `SearchStatistics(path_length=2)` leaves `path_cost` absent and raises
  `ValueError`. Length and cost of zero are valid if both are supplied.
- The record accepts `SearchStatistics(nodes_discovered=1, nodes_expanded=3)`.
  The class checks the two counts individually, so it can store counts from
  a strategy that expands a discovered coordinate more than once. The current
  built-in searches avoid repeated expansions.
- The record can also be constructed with arbitrary nonnegative path metrics
  as a pair. `SearchResult` checks the specified length against the path it
  carries. The algorithms calculate the cost against the maze.
  [Statistics tests](../../tests/test_search_statistics.py) · [Search result](result.md)

## Design Decisions

The exploration measurements are available even when the answer is failure.
Using two optional path fields lets the application distinguish a zero-move
solution from a search with no path. The GUI displays missing path measurements
as `N/A` and displays actual zeros as numbers.
[Result formatting](../../maze/gui/window.py#L61-L73)

To compare runs, use the same maze and read the metrics separately. Discovered
cells include pending work, while expansions count the start of neighbor
processing. In DFS this is when a frame's neighbor iterator is initialized,
even if search succeeds before all its neighbors are consumed. The heap-based
searches skip stale entries before expansion, and an improved route to a known
cell keeps one discovery. On success, all five strategies count the goal as
discovered and return before expanding it. Different priorities and traversal
orders can give different counts for the same path. Equal expansion counts can
also involve different work per expansion, such as queue or heap operations.
[DFS](../dfs.md) · [UCS](../ucs.md) · [Shared Best-First engine](../best_first.md)

The record validates a fixed set of four fields, so its own construction takes
constant time and auxiliary space under the usual integer-cost model. The
exploration and path-cost work happen in the caller.

## Key Takeaways

Discovered and expanded describe different points in the search. Path length
counts moves and path cost sums entry weights. The two path measurements are
present together or absent together.
