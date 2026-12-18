# Breadth-First Search

Follow the walkthrough alongside [maze/search/bfs.py](../maze/search/bfs.py).

## Overview

Breadth-First Search (BFS) finds a route from the start to the goal with the fewest legal moves.
It explores a layer of cells at a given distance from the start before processing the next
layer. Each cardinal move adds one to that distance. When all legal moves have the same
cost, a shortest-move path is also a minimum-cost path. With different cell costs, a longer
route can be cheaper. BFS uses the weights when it totals the returned path.

The frontier is a first-in, first-out (FIFO) queue backed by a `deque`. A set tracks unique
discoveries, a dictionary stores parent links, a list records ordered search events, and
an integer counts expansions.

## Source File Structure

- Lines 1–12 document the module and import the queue, maze types, and shared helpers.
- Lines 15–30 define the search method, validate the endpoints, and initialize the search.
- Lines 32–61 process the queue. Dequeuing the goal triggers a successful return, while
  dequeuing another cell triggers neighbor discovery.
- Lines 63–73 return the exploration counts after the queue empties.

## Line-by-Line Explanation

### Lines 1–3 · Module and queue import

```python
"""Breadth-first search for a shortest-move path through a maze."""

from collections import deque
```

The first string is the module docstring. `from collections import deque` binds the
standard-library double-ended queue class to the name `deque`. Both adding at the
right and removing from the left take constant time, which makes those operations
a good fit for FIFO traversal.

### Lines 5–12 · Maze and search helpers

```python
from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints
```

- Lines 5–6 import the `Coordinate` type alias, a zero-based `(row, column)` tuple of two
  integers, and the `Maze` class that provides endpoints, neighbors, and movement costs.
  [Coordinates](../maze/coordinates.py) · [Maze](../maze/maze.py)
- Line 7 imports the helper that computes the cost of a complete path.
  [Path cost](../maze/search/cost.py)
- Line 8 binds two names from the event module. `SearchEvent` records a coordinate and a
  `SearchEventType` such as `DISCOVERED`, `EXPANDED`, or `GOAL_FOUND`.
  [Search events](../maze/search/events.py)
- Line 9 imports the function that follows the search's parent links to build a path.
  [Path reconstruction](../maze/search/path.py)
- Lines 10–11 import the immutable result and statistics records. The result carries the
  outcome, path, statistics, and event sequence. The statistics hold four measurements.
  [Search result](../maze/search/result.py) · [Search statistics](../maze/search/statistics.py)
- Line 12 imports the shared pre-search check for valid, walkable endpoints.
  [Endpoint validation](../maze/search/validation.py)

### Lines 15–24 · Search entry point and validation

```python
class BreadthFirstSearch:
    """Explore walkable cells in FIFO order, independent of movement cost."""

    def search(self, maze: Maze) -> SearchResult:
        """Return a shortest-move path and the events emitted during exploration.

        A goal is discovered when queued, then reported as found when dequeued;
        it is never expanded.
        """
        validate_search_endpoints(maze)
```

The class exposes one instance method. `self` receives the algorithm instance and the
search state is local to the call. `maze: Maze` annotates the parameter and
`-> SearchResult` annotates the return type. The signature satisfies the project's
`SearchAlgorithm` protocol through the matching method. The docstrings describe the
class's traversal order and the method's event timing. [Search interface](../maze/search/interface.py)

The validation call supplies the runtime checks for the input. It requires a `Maze` and
looks up both endpoints through `maze.get_cell()`, which checks coordinate shape, integer
indices, and bounds. An invalid type raises `TypeError`, an out-of-bounds coordinate
raises `IndexError`, and an endpoint wall raises `ValueError`. Validation runs before
seeding the frontier, so every search starts from legal endpoints.

### Lines 26–30 · Seed the search

```python
frontier = deque([maze.start])
discovered = {maze.start}
parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
nodes_expanded = 0
```

- Line 26 passes a one-element list to `deque`. The start is the first cell waiting for
  processing.
- Line 27 creates a set with the start already recorded. Membership is fast, and
  recording the start now prevents a later move back to it from adding it to the queue.
- Line 28 initializes the parent dictionary. A dictionary maps a key to a value.
  `dict[Coordinate, Coordinate | None]` describes coordinate keys whose values may be a
  predecessor coordinate or `None`. `None` marks the start as the root of the parent
  chain. The annotation documents the expected contents.
- Line 29 starts the event list with a `DISCOVERED` record for the start. The list keeps
  the order in which observations occur.
- Line 30 counts zero expansions because the search has yet to scan any neighbors.

### Lines 32–38 · Dequeue the next cell and test for success

```python
while frontier:
    current = frontier.popleft()
    if current == maze.goal:
        events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
        path = reconstruct_path(parents, maze.start, maze.goal)
        if not path:
            raise RuntimeError("goal reached without a parent path")
```

A nonempty `deque` is truthy, so `while frontier` runs until the queue empties or a return
ends the search. `popleft()` removes and returns the oldest queued coordinate. Assignment
binds it to `current`, and `==` compares that coordinate's row and column with the goal.

The implementation tests the goal when it becomes the current cell. On first discovery,
the goal already has a shortest-move parent chain. Waiting for its FIFO turn preserves the
expansions of any entries ahead of it and gives `GOAL_FOUND` the meaning “the search has
selected the goal for processing.” The branch logs that event and returns before the
goal's neighbors are scanned.

`reconstruct_path` follows parents from the goal back to the start, reverses the sequence,
and gives back a tuple containing both endpoints. An empty tuple is falsey, so
`if not path` catches a missing goal entry. `raise RuntimeError(...)` stops the call and
signals a broken invariant because every queued cell should have a parent record. The
helper also checks the parent chain for problems such as cycles or missing links.

### Lines 39–45 · Compute the solution measurements

```python
path_cost = calculate_path_cost(maze, path)
statistics = SearchStatistics(
    nodes_discovered=len(discovered),
    nodes_expanded=nodes_expanded,
    path_length=len(path) - 1,
    path_cost=path_cost,
)
```

`calculate_path_cost` checks the coordinates and moves, then sums the cost of entering each
destination along the path. The initial position contributes zero. The goal contributes
its cell cost when the path takes a move into it. This is the first point at which BFS uses
the weights.

The named arguments fill the four fields of `SearchStatistics`.

| Field | Meaning |
| --- | --- |
| `nodes_discovered` | `len(discovered)` counts distinct reached cells, including the start, the goal, and any cells still in the queue. |
| `nodes_expanded` | Counts cells for which neighbor exploration began, including dead ends. The goal stops the search before this count is incremented. |
| `path_length` | `len(path)` counts the coordinates in the solution. Subtracting one counts the moves between consecutive coordinates. |
| `path_cost` | Total movement cost of the returned path. |

### Lines 46–51 · Return a successful result

```python
return SearchResult(
    found=True,
    path=path,
    statistics=statistics,
    events=tuple(events),
)
```

`SearchResult` packages the success flag, reconstructed path, statistics, and event log.
`tuple(events)` copies the mutable list into an immutable ordered sequence suitable for
the result. `return` immediately ends the method, even if the queue still contains cells.

### Lines 53–57 · Expand a non-goal cell

```python
events.append(SearchEvent(SearchEventType.EXPANDED, current))
nodes_expanded += 1
for neighbor in maze.get_neighbors(current):
    if neighbor in discovered:
        continue
```

If execution reaches line 53, the current cell is a non-goal cell. Appending `EXPANDED`
records the start of neighbor exploration, and `+= 1` increases the integer count.
`maze.get_neighbors(current)` supplies a list of walkable, in-bounds cardinal neighbors
in up, right, down, left order. The `for` loop reads that list in order.
[Maze neighbors](../maze/maze.py#L85-L101) · [Direction order](../maze/coordinates.py#L8-L14)

`neighbor in discovered` tests set membership. When it is true, `continue` skips the rest
of this `for` iteration and advances to the next neighbor. This handles reverse moves and
converging routes without requeueing a cell or changing its parent.

### Lines 58–61 · Queue each newly discovered cell

```python
discovered.add(neighbor)
parents[neighbor] = current
frontier.append(neighbor)
events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))
```

The set insertion marks the cell immediately, so a competing route will see it as
discovered even while it waits in the queue. Subscript assignment in the dictionary stores
`current` as the neighbor's predecessor. `append()` adds the neighbor at the right of the
queue, behind all older entries, and the final line records the discovery.

This preserves the layer order. When processing a cell at distance `d`, each new neighbor
is one move farther along its parent chain. Every cell that could have discovered that
neighbor by a shorter route would have been processed in an earlier layer. Thus the first
parent link fixes a minimum-move route. Equal-length choices follow the order in which
the queue and neighbor list present them.

### Lines 63–73 · Return after queue exhaustion

```python
statistics = SearchStatistics(
    nodes_discovered=len(discovered),
    nodes_expanded=nodes_expanded,
    path_length=None,
    path_cost=None,
)
return SearchResult(
    found=False,
    statistics=statistics,
    events=tuple(events),
)
```

An empty queue after the loop means every cell reachable from the start was expanded.
The statistics retain the counts and use `None` for both unavailable solution metrics.
The result declares failure and uses its default empty tuple `()` for `path`. The event
tuple retains the full exploration history.

## Step-by-Step Execution Example

Use the following two-row maze. `S` is the start, `G` is the goal, and only `A` costs 9 to
enter. Every other cell costs 1.

```text
S A G
B C D
```

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)
result = BreadthFirstSearch().search(maze)
```

Initially the queue is `[S]` with its front on the left. The discovered set contains `S`,
`parents[S]` is `None`, and the log contains `DISCOVERED(S)`. The expansion count is 0.

| Current dequeued | Neighbor processing and parent updates | Queue afterward |
| --- | --- | --- |
| `S` | Discover `A` (right) and then `B` (down). Both get parent `S`. | `[A, B]` |
| `A` | Discover `G` (right) and `C` (down) with parent `A`. Skip `S` (left), which is already discovered. | `[B, G, C]` |
| `B` | Skip `S` (up) and `C` (right). The parent of `C` stays `A`. | `[G, C]` |
| `G` | Emit `GOAL_FOUND` and reconstruct the path. | `[C]` at return |

The parent chain `G → A → S` yields `((0, 0), (0, 1), (0, 2))` in start-to-goal order.
`G` is discovered during the expansion of `A`, `B` is expanded next, and then `G` is
found. At return, `C` remains queued and `D` remains undiscovered.

| Discovered | Expanded | Path length | Path cost |
| ---: | ---: | ---: | ---: |
| 5 | 3 | 2 moves | 10 |

The selected path costs `9 + 1 = 10`. The four-move route `S → B → C → D → G` costs 4.
[Uniform-Cost Search](ucs.md) traces that route using accumulated cost as its priority.

## Complexity Analysis

Let `V` be the number of walkable cells reachable from the start and `E` the number of
directed legal moves among those cells. Count each direction separately for a pair of
adjacent cells. The bounds below include the work to build the result and exclude the
input grid's storage.

- **Time is `O(V + E)`.** Each reached cell is enqueued at most once and each expanded
  cell's neighbor list is scanned once. Queue operations are constant time and set and
  dictionary operations take expected constant time. Each neighbor lookup tries four
  directions. The path and event processing at return take at most `O(V)` time.
- **Space is `O(V)`.** The queue, discovered set, parent map, and event log each contain
  at most a constant amount of data per reached cell. The path helper and result fit
  within that bound.

In this grid `E ≤ 4V`, so the time bound reduces to `O(V)`. Tree-search bounds in terms
of branching and depth count separate walks to the same location. This graph search
uses a discovered set and processes each coordinate at most once.

## Important Edge Cases

- **Start equals goal.** Dequeuing the start immediately succeeds. The result path is
  `(maze.start,)`, the events are `DISCOVERED` then `GOAL_FOUND`, and the four
  statistics are `(1, 0, 0, 0)` in field order.
- **Unreachable goal.** The queue empties after exploring the start's reachable region.
  All discovered cells were expanded, `found` is `False`, the path is empty, and both
  path metrics are `None`.
- **Walls and invalid endpoints.** Neighbor lookup omits walls and out-of-bounds moves.
  A wall at either endpoint, even if the two endpoints coincide, fails validation.
- **Weighted cells.** With fixed endpoints and walls, changing valid cell costs leaves
  discovery order and parent selection governed by the same moves. The final cost can
  differ even when the path is the same.
- **Repeated states.** Discovery before enqueueing gives each reached cell one parent
  record and one queue entry. This is what lets a cyclic maze finish in graph-search
  time.

## Key Takeaways

FIFO processing visits distance layers in order and makes first discovery sufficient for
a shortest-move parent chain. The goal is reported when it reaches the front of the queue,
and the path's weighted cost is calculated after reconstruction.
