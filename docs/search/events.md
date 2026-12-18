# Search Events

Follow the walkthrough alongside [maze/search/events.py](../../maze/search/events.py).

## Overview

The search algorithms record important operations as `SearchEvent` values.
Each event has a type and a cell coordinate. The algorithms append events as
they search and put the sequence into `SearchResult.events`. The GUI can then
animate that sequence after the search has completed. The event record carries
the operation and position. Its place in the log supplies its order.
[Search result](result.md) · [Execution timing](timing.md)

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `dataclasses.dataclass` | Generates the constructor and value comparison for the event record. |
| `enum.StrEnum` | Provides a fixed set of named members backed by string values. |
| `Coordinate` | Describes the row and column of the cell associated with an event. [Coordinates](../core/coordinates.md) |

## Line-by-Line Explanation

### Lines 1–6 · Module docstring and imports

```python
"""Individual steps performed by maze search algorithms."""

from dataclasses import dataclass
from enum import StrEnum

from maze.coordinates import Coordinate
```

The first string introduces the module. The three imports bind the decorator,
the enumeration base class, and the coordinate alias so the two class
definitions below can use them directly.

### Lines 9–12 · Define the named search operations

```python
class SearchEventType(StrEnum):
    DISCOVERED = "discovered"
    EXPANDED = "expanded"
    GOAL_FOUND = "goal_found"
```

Inheriting from `StrEnum` makes each named attribute an enumeration member
with the assigned string value. For example, `SearchEventType.DISCOVERED` is
a member with value `"discovered"`. While a string-backed member can compare
equal to its value, callers pass the member to the event constructor.

| Member | Meaning in the current searches |
| --- | --- |
| `DISCOVERED` | A coordinate is first recorded as reached. The start is discovered at initialization, and a newly reached neighbor joins the search frontier or stack. |
| `EXPANDED` | The search begins processing a non-goal coordinate's neighbors. Even a cell with no eligible neighbors can be expanded. |
| `GOAL_FOUND` | The search takes the goal as its current coordinate and commits to the success branch. |

Discovery can happen while a cell is still waiting for its turn. BFS reports
the goal when it is removed from the queue. DFS reports it when its new frame
reaches the top of the stack for processing. UCS and the two Best-First policies
report it on an accepted heap pop. On success, each algorithm takes the goal
branch before the expansion code. The goal gets `DISCOVERED` and `GOAL_FOUND`
events. When a heap-based loop improves the route to a known coordinate, that
coordinate still has just its original discovery event.
[BFS](../bfs.md) · [DFS](../dfs.md) · [UCS](../ucs.md) ·
[Shared Best-First engine](../best_first.md)

### Lines 15–20 · Declare an immutable event record

```python
@dataclass(frozen=True, slots=True)
class SearchEvent:
    """A search operation associated with one grid coordinate."""

    event_type: SearchEventType
    position: Coordinate
```

The decorator generates an initializer with two required fields. The type
annotations describe those fields, so callers can use
`SearchEvent(SearchEventType.DISCOVERED, (0, 0))` or give both arguments by
name. The generated equality method compares events by these field values.
The class docstring describes the association between the operation and the
cell.

`frozen=True` guards ordinary field assignment and deletion. Attempting to
replace `event.position` raises `FrozenInstanceError`, and the coordinate
tuple also has fixed items. `slots=True` stores the fields in slots, without
a regular per-instance attribute dictionary.

### Lines 22–26 · Check the event type and coordinate shape

```python
def __post_init__(self) -> None:
    if not isinstance(self.event_type, SearchEventType):
        raise TypeError("event_type must be a SearchEventType member")
    if not isinstance(self.position, tuple) or len(self.position) != 2:
        raise TypeError("position must be a tuple of two integers")
```

The generated initializer calls `__post_init__()` after assigning both fields.
The first check requires an instance of `SearchEventType`, so a raw string like
`"discovered"` raises `TypeError`. The next condition requires a tuple with
two items. `or` short-circuits when the value fails the tuple test, and `len()`
checks the item count only for tuples. A list such as `[0, 0]` fails this check.

### Lines 27–31 · Require non-Boolean integer components

```python
if any(
    isinstance(index, bool) or not isinstance(index, int)
    for index in self.position
):
    raise TypeError("position must be a tuple of two integers")
```

The generator expression produces a Boolean test for each component in the
position. `any()` stops at the first true test. The first part explicitly
rejects `bool`, whose values would pass an integer instance check, and the
second part rejects other non-integers. An invalid coordinate raises
`TypeError` during construction. Successful validation checks the coordinate
format. Its relation to a specific maze is checked by the consumers that
have that maze available.

## Practical Examples

### Observe the order of a real BFS event log

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.events import SearchEvent, SearchEventType

maze = Maze(2, 2)
start, right, down, goal = (0, 0), (0, 1), (1, 0), (1, 1)
expected = (
    SearchEvent(SearchEventType.DISCOVERED, start),
    SearchEvent(SearchEventType.EXPANDED, start),
    SearchEvent(SearchEventType.DISCOVERED, right),
    SearchEvent(SearchEventType.DISCOVERED, down),
    SearchEvent(SearchEventType.EXPANDED, right),
    SearchEvent(SearchEventType.DISCOVERED, goal),
    SearchEvent(SearchEventType.EXPANDED, down),
    SearchEvent(SearchEventType.GOAL_FOUND, goal),
)
assert BreadthFirstSearch().search(maze).events == expected
```

The right neighbor is considered before the down neighbor. Expanding the
right neighbor discovers the goal and queues it behind the down neighbor.
BFS still expands the down neighbor before taking the goal from the queue.
That is why the goal's discovery and success events can have other work
between them.

### Construct an event from a known enum value

```python
from maze.search.events import SearchEvent, SearchEventType

kind = SearchEventType("expanded")
event = SearchEvent(event_type=kind, position=(1, 0))
assert event.event_type is SearchEventType.EXPANDED
assert event.event_type.value == "expanded"
assert event.position == (1, 0)
```

The enum call selects the member with that string value. The event constructor
then receives a member and a valid coordinate tuple.

## Edge Cases

- A raw string, an integer, or `None` in `event_type` raises `TypeError`.
  An invalid container, item count, or component type for the position also
  raises `TypeError`.
- An integer pair like `(-1, 99)` passes record validation. When drawing against
  a particular maze, the renderer separately checks bounds, walkability, and
  that a `GOAL_FOUND` event refers to the actual goal.
- A start that is already the goal produces `DISCOVERED` followed by
  `GOAL_FOUND` for the same position. An unsuccessful search still has its
  exploration events and ends without `GOAL_FOUND`.
- A cell can occur more than once in a log, commonly in both a discovery and
  an expansion. The record type validates one event at a time, and the result
  container preserves the sequence it receives.
  [Event tests](../../tests/test_search_events.py) · [Search result](result.md)

## Design Decisions

An event describes one operation in a format all strategies can emit. The
search builds an ordered list while it runs and converts it to a tuple in
the result. That lets the application consume the finished sequence without
accessing a queue, stack, or heap inside the algorithm.

The window reads one event at its current index and passes it to
`draw_search_event()`. The renderer chooses an outline color for the event
type and replaces the previous exploration outline at that position. Playback
advances the index until the events are consumed. The window then removes the
exploration overlays and draws the solution path if a path was found.
[Window playback](../../maze/gui/window.py#L174-L209) ·
[Event renderer](../../maze/gui/renderer.py#L121-L166)

Validation of an individual event takes constant time and space because there
are two fields and two coordinate components. The caller's log grows in
proportion to the number of recorded events.

## Key Takeaways

An event records one typed operation at one coordinate. The search determines
when a cell is discovered, expanded, or accepted as the goal. The ordered
result tuple lets the GUI replay those decisions later.
