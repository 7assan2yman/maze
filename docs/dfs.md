# Depth-First Search

Follow the walkthrough alongside [maze/search/dfs.py](../maze/search/dfs.py).

## Overview

Depth-First Search (DFS) finds a legal route by following one branch as far as possible
before returning to try another. The branch order comes from the maze's neighbor order.
A route found early in that order may take more moves or cost more than another route.
Changing cell weights affects the reported cost, while branch selection still follows
the same neighbor order.

This iterative implementation uses a Python list as a last-in, first-out stack. Each
entry holds a coordinate and its progress through that cell's neighbor list. A discovered
set prevents revisits, a parent dictionary remembers discovery links, and an event list
and counter record exploration.

## Source File Structure

- Lines 1–12 introduce the module and import the iterator type and shared search tools.
- Lines 15–28 define the public method, validate the maze, and seed the stack and records.
- Lines 30–55 handle the first visit to the top frame, including success when it is the goal.
- Lines 57–68 resume a frame, backtrack when it is exhausted, or descend to a new neighbor.
- Lines 70–80 return an unsuccessful result once all frames have been exhausted.

## Line-by-Line Explanation

### Lines 1–3 · Module and iterator import

```python
"""Iterative depth-first search through a maze."""

from collections.abc import Iterator
```

The module docstring identifies the implementation as iterative. `Iterator` is imported
for the stack annotation. An iterator yields one item at a time and remembers its position
between calls. `Iterator[Coordinate]` describes one whose items are coordinates.

### Lines 5–12 · Maze and search imports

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

- Lines 5–6 import the zero-based `(row, column)` coordinate alias and the `Maze` class,
  which supplies the endpoints and legal neighbors. [Coordinates](../maze/coordinates.py)
  · [Maze](../maze/maze.py)
- Line 7 imports the helper that totals a completed route's legal movement costs.
  [Path cost](../maze/search/cost.py)
- Line 8 imports the record for one event and the enum of event types.
  [Search events](../maze/search/events.py)
- Line 9 imports the helper that turns parent links into the start-to-goal path.
  [Path reconstruction](../maze/search/path.py)
- Lines 10–11 import the records for the outcome and its measurements.
  [Search result](../maze/search/result.py) · [Search statistics](../maze/search/statistics.py)
- Line 12 imports the endpoint check that runs before a stack is created.
  [Endpoint validation](../maze/search/validation.py)

### Lines 15–20 · Define the search method and validate its input

```python
class DepthFirstSearch:
    """Explore the first available branch before trying its siblings."""

    def search(self, maze: Maze) -> SearchResult:
        """Return a path, exploration statistics, and events in traversal order."""
        validate_search_endpoints(maze)
```

The class offers `search` as its public operation. Python supplies `self` when the method
is called on an instance. The type hints declare a `Maze` argument and a `SearchResult`
return value, matching the structural `SearchAlgorithm` interface. The docstrings
describe the branch order and result. [Search interface](../maze/search/interface.py)

The first call enforces the runtime input requirements. The helper requires a `Maze`
and uses `get_cell()` to validate the coordinates and check walkability for both
endpoints. Malformed coordinates or an invalid maze type raise `TypeError`,
out-of-bounds positions raise `IndexError`, and endpoint walls raise `ValueError`.

### Lines 22–28 · Record the start and create its stack frame

```python
discovered = {maze.start}
parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
nodes_expanded = 0
stack: list[tuple[Coordinate, Iterator[Coordinate] | None]] = [
    (maze.start, None)
]
```

- Lines 22–23 record the start in a set and in the parent dictionary. Set membership
  prevents later revisits. Coordinate tuples can serve as dictionary keys, and the
  start's `None` value marks the root that has no predecessor.
- Lines 24–25 log the start's discovery and set the expansion counter to zero. A cell
  can be discovered before its neighbors are inspected.
- Lines 26–28 initialize a list containing one frame. The nested type annotation
  describes a list of two-item tuples. A frame's first item is the coordinate. Its
  second item is either an iterator over that cell's neighbors or `None`, meaning its
  expansion has yet to start. The start gets a fresh frame.

### Lines 30–37 · Inspect the top frame and check a fresh cell for success

```python
while stack:
    current, neighbors = stack[-1]
    if neighbors is None:
        if current == maze.goal:
            events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
            path = reconstruct_path(parents, maze.start, maze.goal)
            if not path:
                raise RuntimeError("goal reached without a parent path")
```

`while stack` repeats as long as the list has frames. Negative index `-1` selects the
last item, so `stack[-1]` reads the top frame and leaves it in place. Tuple unpacking
binds its coordinate to `current` and its saved iterator or marker to `neighbors`.

`neighbors is None` tests identity with Python's singleton `None`. A comparison with
`== None` would invoke equality. An exhausted iterator is still an iterator
object and is handled later by `StopIteration`. The fresh-frame guard means a cell's
goal check and initial expansion happen only on its first turn at the top.

When the fresh cell matches the goal, the search logs `GOAL_FOUND` before scanning any
of its neighbors. `reconstruct_path` follows the stored predecessors from goal to
start and reverses them into a tuple that includes both endpoints. `if not path` detects
an empty tuple, which would signal a missing goal entry despite having reached it.
`raise RuntimeError(...)` stops the call with that invariant error. The helper also
rejects malformed parent chains, such as a cycle or a missing intermediate link.

### Lines 38–44 · Measure the reconstructed route

```python
path_cost = calculate_path_cost(maze, path)
statistics = SearchStatistics(
    nodes_discovered=len(discovered),
    nodes_expanded=nodes_expanded,
    path_length=len(path) - 1,
    path_cost=path_cost,
)
```

`calculate_path_cost` checks that the path uses legal moves and sums the destination-cell
costs. The initial cell is free and entering the goal normally costs the goal's weight.
This calculation happens after DFS has chosen the route.

| Field | Value recorded on success |
| --- | --- |
| `nodes_discovered` | The number of distinct cells in `discovered`, including the start, goal, and cells in branches already left behind. |
| `nodes_expanded` | The number of cells whose neighbor iteration began. This includes dead ends and excludes the goal. |
| `path_length` | The number of moves. `len(path) - 1` accounts for the path tuple containing both endpoints. |
| `path_cost` | The total cost of the moves in the returned path. |

### Lines 45–50 · Return the successful result

```python
return SearchResult(
    found=True,
    path=path,
    statistics=statistics,
    events=tuple(events),
)
```

`return` exits the method with the success flag, route, measurements, and event log.
`tuple(events)` converts the appendable list into an immutable sequence in traversal order.
The active stack still holds frames at the moment of return.

### Lines 52–55 · Start expanding a fresh non-goal cell

```python
events.append(SearchEvent(SearchEventType.EXPANDED, current))
nodes_expanded += 1
stack[-1] = (current, iter(maze.get_neighbors(current)))
continue
```

The event and counter record the beginning of neighbor exploration. `maze.get_neighbors`
builds the list of walkable, in-bounds neighbors in up, right, down, left order.
`iter(...)` obtains a list iterator positioned before its first item. The assignment
replaces the tuple in the last list slot with a new tuple holding that iterator.
The local `neighbors` variable still holds `None` from line 31 for this iteration.
`continue` restarts the `while` loop so it re-reads the updated frame.
[Maze neighbors](../maze/maze.py#L85-L101) · [Direction order](../maze/coordinates.py#L8-L14)

### Lines 57–61 · Consume one neighbor or backtrack

```python
try:
    neighbor = next(neighbors)
except StopIteration:
    stack.pop()
    continue
```

`next(neighbors)` returns the next coordinate and advances the saved iterator. On
exhaustion it raises `StopIteration`. The `try` / `except` handles that specific
exception as normal control flow. `stack.pop()` removes the last frame and `continue`
starts another pass. The previous frame, if present, is now on top with its iterator
still pointing to the next candidate. Popping the root leaves the stack empty.

This is backtracking. The frame holds the same progress a recursive DFS would keep in
its suspended call. Bulk-pushing the neighbors in list order would visit the last
neighbor first. Even reversing that push order could change discovery and parent links
if all siblings were marked discovered before descending. Here the iterator offers one
neighbor at a time and postpones the remaining siblings until that branch is finished.

### Lines 63–68 · Skip repeats or descend to a new cell

```python
if neighbor in discovered:
    continue
discovered.add(neighbor)
parents[neighbor] = current
events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))
stack.append((neighbor, None))
```

If the candidate is already discovered, `continue` keeps the current frame active and
lets the next pass call `next()` again. The existing parent stays in place.
For a new coordinate, the code adds it to the set, assigns its parent to the current
cell, and logs `DISCOVERED`. The new frame goes on top of the list. Its `None` marker
ensures that the neighbor gets its goal check and possible expansion on the next pass.
The parent frame remains below with its iterator ready to resume.

### Lines 70–80 · Return after the last frame is popped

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

Stack exhaustion means every branch reachable from the start was examined. The
`None` path metrics mark the absence of a solution. The failure result uses the
default empty `path` tuple and still includes statistics and the ordered event tuple.

## Step-by-Step Execution Example

In this maze, `#` is a wall, `A` costs 5, and `G` costs 2. All other walkable cells
cost 1. The goal is the cell directly below the start.

```text
S A B
G C #
D E F
```

```python
from maze.maze import Maze
from maze.search.dfs import DepthFirstSearch

maze = Maze(3, 3)
maze.set_endpoints((0, 0), (1, 0))
maze.set_wall((1, 2))
maze.set_cost((0, 1), 5)
maze.set_cost((1, 0), 2)
result = DepthFirstSearch().search(maze)
```

The initial stack is `S?`, where `?` means a fresh frame with `None`. `X[YZ]` means
that the frame for `X` has `Y` and then `Z` left to yield. `X[]` has no neighbors
left to yield. The stack is shown bottom to top, with the active frame on the right.
The start is discovered with parent `None` and zero expansions. Rows group the loop
passes for each action.

| Current | Neighbor processing and state changes | Stack after the action |
| --- | --- | --- |
| `S` | Expand with neighbors `[A, G]`. Discover `A` with parent `S`. | `S[G] A?` |
| `A` | Expand with `[B, C, S]`. Discover `B` with parent `A`. | `S[G] A[CS] B?` |
| `B` | Expand with `[A]`. Skip discovered `A`. Its iterator is then exhausted, so pop `B`. | `S[G] A[CS]` |
| `A` | Resume at `C`. Discover it with parent `A`. | `S[G] A[S] C?` |
| `C` | Expand with `[A, E, G]`. Skip `A` and discover `E` with parent `C`. | `S[G] A[S] C[G] E?` |
| `E` | Expand with `[C, F, D]`. Skip `C` and discover `F` with parent `E`. | `S[G] A[S] C[G] E[D] F?` |
| `F` | Expand with `[E]`. Skip `E`, exhaust the iterator, and pop `F`. | `S[G] A[S] C[G] E[D]` |
| `E` | Resume at `D` and discover it with parent `E`. | `S[G] A[S] C[G] E[] D?` |
| `D` | Expand with `[G, E]`. Discover `G` with parent `D`. | `S[G] A[S] C[G] E[] D[E] G?` |
| `G` | The fresh frame matches the goal. Record `GOAL_FOUND` and return. | `S[G] A[S] C[G] E[] D[E] G?` |

Both `B` and `F` were discovered and expanded. They remain in the log and parent
dictionary after backtracking. The traversal stack holds the branch currently being
explored and the cursors needed to resume it. At success, its coordinates happen to
match the solution's parent chain. The code builds the path from the goal's parents,
so the returned tuple contains only `S → A → C → E → D → G`, with no iterator state
or discarded branches.

The coordinate path is `((0, 0), (0, 1), (1, 1), (2, 1), (2, 0), (1, 0))`.
The cost is calculated at the end as `5 + 1 + 1 + 1 + 2 = 10`. The one-move alternative
`S → G` costs 2, illustrating the effect of DFS's branch order.

| Discovered | Expanded | Path length | Path cost |
| ---: | ---: | ---: | ---: |
| 8 | 7 | 5 moves | 10 |

## Complexity Analysis

Let `V` count walkable cells reachable from the start, `E` count directed legal moves
among them, and `D` be the maximum number of active frames. With expected
constant-time set and dictionary operations, the graph search takes `O(V + E)` time.
Each cell gets at most one frame, and its iterator yields each of its neighbors at most
once. The work to reconstruct and validate the path and package the events is `O(V)`.
The grid gives `E ≤ 4V`, so the time bound is `O(V)` here.

The stack and the neighbor lists its iterators retain use `O(D)` space because each list
holds at most four coordinates. The discovered set, parent dictionary, events, and
returned path can take `O(V)` space. Since `D ≤ V`, total space beyond the input grid is
`O(V)`. A DFS tree search may revisit the same location along separate branches. The
global discovered set gives this implementation a bound in terms of graph size even
when a maze has cycles.

## Important Edge Cases

- **Start equals goal.** The first frame succeeds while still fresh. The result contains
  one coordinate, `DISCOVERED` and `GOAL_FOUND`, and statistics `(1, 0, 0, 0)` in field order.
- **Unreachable goal.** Each reachable frame eventually pops. The failure result has an
  empty path, equal discovery and expansion counts, and `None` for both path metrics.
- **Walls.** Legal neighbor lists omit walls and out-of-bounds positions. A wall at either
  endpoint raises a validation error before the stack is seeded.
- **Weighted cells.** Traversal follows the same neighbor order after a weight change.
  The final cost calculation accounts for any changed weights on the selected path.
- **Already discovered cells.** An entry in the discovered set survives its frame being
  popped. A later encounter skips the coordinate and retains its original parent.
- **Deep corridors.** The stack is a list in memory, so depth is handled without adding
  recursive Python calls.

## Key Takeaways

Each frame preserves its neighbor iterator while DFS explores a child. Exhausting a frame
resumes its predecessor, and permanent discovery marks keep cycles from repeating work.
Parent links produce the selected route, whose length and cost depend on the branch order.
