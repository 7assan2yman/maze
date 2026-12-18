# Search Results

Follow the walkthrough alongside [maze/search/result.py](../../maze/search/result.py).

## Overview

`SearchResult` packages the outcome of one search. It carries a success flag,
an ordered path, optional statistics, and an ordered sequence of search events.
The built-in search algorithms create it after reconstructing a successful path
or exhausting their frontier. This gives callers the same record format across
all five strategies.

The path and statistics describe the outcome. The events describe the exploration
that led to it. The GUI uses the event sequence for playback and the outcome for
the final display. The timing wrapper returns the result alongside a separate
elapsed time. [Search interface](interface.md) · [Search events](events.md) ·
[Search statistics](statistics.md) · [Timing](timing.md)

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `dataclasses.dataclass` | Generates the initializer and field-based comparison for the result record. |
| `Coordinate` | Annotates each row-column pair in the path. [Coordinates](../core/coordinates.md) |
| `SearchEvent` | Describes and supplies the runtime type for each event entry. [Search events](events.md) |
| `SearchStatistics` | Supplies the optional measurement record and its runtime type. [Search statistics](statistics.md) |

## Line-by-Line Explanation

### Lines 1–7 · Module docstring and imports

```python
"""Final outcomes of maze search algorithms."""

from dataclasses import dataclass

from maze.coordinates import Coordinate
from maze.search.events import SearchEvent
from maze.search.statistics import SearchStatistics
```

The first string is the module docstring. The import statements bind the
names used to define and validate the result. `Coordinate` describes path
items in the annotation. The two record classes are used both in annotations
and in the runtime `isinstance()` checks below.

### Lines 10–17 · Define the frozen record and the default values

```python
@dataclass(frozen=True, slots=True)
class SearchResult:
    """Final search outcome, with optional measurements and ordered events."""

    found: bool
    path: tuple[Coordinate, ...] = ()
    statistics: SearchStatistics | None = None
    events: tuple[SearchEvent, ...] = ()
```

The class docstring describes the record. The dataclass decorator creates
the initializer from the four fields in the order shown and supplies
field-based equality. `frozen=True` blocks ordinary field reassignment and
deletion, and `slots=True` stores the declared fields in slots. The path and
event tuples have fixed items, and the event and statistics records are
themselves frozen. Empty tuples make safe defaults because their contents
cannot be changed.

| Field | Required value or default |
| --- | --- |
| `found` | Required Boolean. `True` reports that the search found a path. `False` reports that it did not. |
| `path` | Defaults to `()`. A successful path is a tuple of coordinates in travel order, including its endpoints. |
| `statistics` | Defaults to `None`. The union annotation allows either a `SearchStatistics` record or the absence of measurements. |
| `events` | Defaults to `()`. `tuple[SearchEvent, ...]` describes an ordered tuple with any number of search events. |

### Lines 19–23 · Validate the flag and path container

```python
def __post_init__(self) -> None:
    if not isinstance(self.found, bool):
        raise TypeError("found must be a boolean")
    if not isinstance(self.path, tuple):
        raise TypeError("path must be a tuple")
```

The generated initializer invokes `__post_init__()` after setting the fields.
It checks that `found` is an actual Boolean. Values such as `1` or `"yes"` raise
`TypeError` despite their truthiness. Next it requires a tuple for `path`.
A list of coordinates fails the container check. The initial type checks give
the later truth and membership tests a well-defined representation.

### Lines 25–32 · Validate each coordinate's shape and components

```python
for coordinate in self.path:
    if not isinstance(coordinate, tuple) or len(coordinate) != 2:
        raise TypeError("path coordinates must be tuples of two integers")
    if any(
        isinstance(index, bool) or not isinstance(index, int)
        for index in coordinate
    ):
        raise TypeError("path coordinates must be tuples of two integers")
```

The loop goes through the path in stored order. `or` short-circuits if a
coordinate fails the tuple test, so `len()` then only checks tuples. The
generator expression in `any()` detects non-integer components, including
Boolean values. The explicit Boolean check matters because `bool` is a
subclass of `int`. Either invalid shape or component type raises `TypeError`.
Maze-specific rules such as bounds, adjacency, and walkability are checked
by the search and its cost helper. [Path cost](cost.md)

### Lines 34–37 · Make path presence agree with the outcome

```python
if self.found and not self.path:
    raise ValueError("a found path must be nonempty")
if not self.found and self.path:
    raise ValueError("an unsuccessful search must have an empty path")
```

The empty tuple is falsey, so the first condition rejects a success flag
without a path. A nonempty tuple is truthy, so the second rejects a path
on failure. A path with one coordinate is nonempty and represents success
at the start with zero moves when the maze's endpoints coincide. The empty
tuple represents the absence of a route.

### Lines 39–52 · Validate optional statistics against the outcome

```python
if self.statistics is not None:
    if not isinstance(self.statistics, SearchStatistics):
        raise TypeError("statistics must be a SearchStatistics instance")
    if self.found:
        if (
            self.statistics.path_length != len(self.path) - 1
            or self.statistics.path_cost is None
        ):
            raise ValueError("statistics must describe the found path")
    elif (
        self.statistics.path_length is not None
        or self.statistics.path_cost is not None
    ):
        raise ValueError("an unsuccessful search cannot have path metrics")
```

`is not None` guards the entire block. A supplied value must be a
`SearchStatistics` instance, so a dictionary with the same keys raises
`TypeError`. On success the path length must equal the number of coordinates
minus one, and a path cost must be present. A cost of zero satisfies the
presence check. The statistics class checks that the cost is a nonnegative
integer. This result check verifies presence, and the search computes the
movement total separately.

The `elif` handles the failure case. Either path metric being present,
including one with value zero, raises `ValueError`. Discovery and expansion
counts remain available on failure because the search may have explored part
of the maze before exhausting its frontier.

### Lines 54–57 · Validate the event tuple

```python
if not isinstance(self.events, tuple):
    raise TypeError("events must be a tuple")
if any(not isinstance(event, SearchEvent) for event in self.events):
    raise TypeError("events must contain SearchEvent objects")
```

The first check requires a tuple. `any()` then scans its entries and stops at
the first one that fails the `SearchEvent` type check. A valid tuple is stored
in the order supplied. An empty tuple is allowed on either outcome.
The constructor checks event types here. The search supplies chronological
ordering and matching statistics. The hook finishes without modifying the
fields.

## Practical Examples

### Successful weighted search

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.events import SearchEvent, SearchEventType
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics

maze = Maze(1, 2)
maze.set_cost(maze.goal, 4)
start, goal = maze.start, maze.goal
expected = SearchResult(
    found=True,
    path=(start, goal),
    statistics=SearchStatistics(2, 1, 1, 4),
    events=(
        SearchEvent(SearchEventType.DISCOVERED, start),
        SearchEvent(SearchEventType.EXPANDED, start),
        SearchEvent(SearchEventType.DISCOVERED, goal),
        SearchEvent(SearchEventType.GOAL_FOUND, goal),
    ),
)
assert BreadthFirstSearch().search(maze) == expected
```

The result contains two coordinates and one move, which costs 4 to enter the
goal. The start is the only expanded cell. Both cells were discovered.

### Unsuccessful search

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.statistics import SearchStatistics

maze = Maze(2, 2)
maze.set_wall((0, 1))
maze.set_wall((1, 0))
result = BreadthFirstSearch().search(maze)

assert result.found is False
assert result.path == ()
assert result.statistics == SearchStatistics(1, 1, None, None)
assert len(result.events) == 2
```

The start was discovered and expanded before the queue emptied. There
is no path, but the exploration fields and events still describe what happened.

### A path containing only the start

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics

maze = Maze(1, 1)
success = BreadthFirstSearch().search(maze)

assert success.found and success.path == (maze.start,)
assert success.statistics == SearchStatistics(1, 0, 0, 0)
assert SearchResult(found=False).path == ()
```

Zero moves still produce a successful path with one coordinate. Failure
uses a tuple with zero coordinates.

## Edge Cases

| Input or state | Behavior |
| --- | --- |
| Success with `()`, or failure with a nonempty path | Raises `ValueError` for the path and flag mismatch. |
| Success with a statistics object whose path length is wrong or whose path cost is absent | Raises `ValueError`. |
| Failure carrying solution metrics such as length and cost zero | Raises `ValueError`. |
| Omitted statistics or empty events | Accepted for either outcome. The built-in algorithms supply both fields. |
| Repeated positions in the path or events | Preserved in order. This class validates records structurally. |
| Coordinates that are valid integer pairs but outside a particular maze | Pass the coordinate shape check. A maze-specific consumer can check where those coordinates refer. |
| Wrong flag, coordinate, container, or nested record type | Raises `TypeError`. |

The tests verify that the constructor preserves path and event ordering,
accepts optional metadata, and rejects inconsistent path metrics.
[Search result tests](../../tests/test_search_result.py)

## Design Decisions

The result gives consumers a single stable snapshot of the search. The
algorithms construct the path with `reconstruct_path()` and calculate the cost
before packaging it. On frontier exhaustion they supply the failure flag,
exploration counts, and event log, with the default empty path.
[Path reconstruction](path.md) · [Path cost](cost.md)

With a result in hand, the window advances through `result.events` by index.
When playback completes, it draws `result.path` if `result.found` is true and
formats the status and available metrics from `result.statistics`. The path
length and cost display `N/A` when their fields are absent. The window supplies
elapsed seconds separately to the formatter.
[Window playback](../../maze/gui/window.py#L183-L209) ·
[Result formatting](../../maze/gui/window.py#L61-L73)

### Complexity

For a valid result with `p` path coordinates and `e` events, validation
takes `Θ(1 + p + e)` time. It checks each coordinate's two components and each
event's type. The statistics and flag checks take constant time. Validation
uses constant auxiliary space because the initializer stores references to the
supplied tuples and statistics record. The caller constructs those tuples.

## Key Takeaways

The flag and path must agree. Optional statistics pair solution metrics
with a successful path and can still report exploration on failure. The event
tuple preserves the search order for the application.
