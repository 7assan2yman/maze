# Uniform-Cost Search

Follow the walkthrough alongside [maze/search/ucs.py](../maze/search/ucs.py).

## Overview

Uniform-Cost Search (UCS) finds a legal path with minimum total movement cost. It
processes tentative routes in order of accumulated cost from the start. A weighted
cell contributes its cost when entered, so several cheap moves can take priority over
a shorter, more expensive route. The project uses a finite maze with positive integer
movement costs, which satisfies the assumptions for UCS's minimum-cost guarantee.

The priority queue is a binary min-heap stored in a list. A counter breaks ties, two
dictionaries store the current best costs and parent links, and a set tracks settled
coordinates. The method also records discovery and expansion events for the caller.

## Source File Structure

- Lines 1–13 introduce the module and import the heap operations and project helpers.
- Lines 16–30 define the entry point, validate the maze, and seed the heap and records.
- Lines 32–57 remove the cheapest entry, settle its cell, and return if it is the goal.
- Lines 59–73 expand non-goal cells and offer new or cheaper routes to the heap.
- Lines 75–85 report failure after the heap is exhausted.

## Line-by-Line Explanation

### Lines 1–4 · Module and standard-library imports

```python
"""Uniform-cost search through a maze."""

import heapq
from itertools import count
```

The first string is the module docstring. `import heapq` binds the module, so this file
calls its operations as `heapq.heappush` and `heapq.heappop`. These maintain a min-heap in
an ordinary list. The smallest entry is available at the root, and the rest of the list
obeys the heap ordering between parents and children. `count` is imported by name to
produce fresh tie-breaker values on demand.

### Lines 6–13 · Maze and search helpers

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

- Lines 6–7 import the coordinate type alias, a zero-based `(row, column)` integer
  tuple, and the maze class that supplies positions, adjacency, and step costs.
  [Coordinates](../maze/coordinates.py) · [Maze](../maze/maze.py)
- Line 8 imports the helper that independently totals the finished path's movement costs.
  [Path cost](../maze/search/cost.py)
- Line 9 imports the coordinate event record and its event type enum.
  [Search events](../maze/search/events.py)
- Line 10 imports the function that reconstructs a path from parent links.
  [Path reconstruction](../maze/search/path.py)
- Lines 11–12 import the immutable outcome and measurements records.
  [Search result](../maze/search/result.py) · [Search statistics](../maze/search/statistics.py)
- Line 13 imports the runtime check for the input maze and its endpoints.
  [Endpoint validation](../maze/search/validation.py)

### Lines 16–21 · Class, method, and validation

```python
class UniformCostSearch:
    """Find paths with minimum accumulated movement cost."""

    def search(self, maze: Maze) -> SearchResult:
        """Expand the cheapest unsettled coordinate and record its search events."""
        validate_search_endpoints(maze)
```

The class exposes a `search` instance method. Python supplies `self` at the call site,
and each search uses fresh local state. The parameter and return annotations match the
project's `SearchAlgorithm` protocol. The docstrings capture the cost objective and the
work performed in the loop. [Search interface](../maze/search/interface.py)

Before allocating the search state, the method checks that `maze` is a `Maze` and both
endpoints are valid walkable cells. The validator calls `get_cell()`, so it propagates
`TypeError` for malformed coordinates and `IndexError` for out-of-bounds coordinates.
It raises `TypeError` for a non-maze input and `ValueError` for an endpoint wall.

### Lines 23–30 · Initialize the heap and bookkeeping

```python
sequence = count()
frontier: list[tuple[int, int, Coordinate]] = []
heapq.heappush(frontier, (0, next(sequence), maze.start))
best_cost: dict[Coordinate, int] = {maze.start: 0}
parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
settled: set[Coordinate] = set()
events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
nodes_expanded = 0
```

- Lines 23–25 create the counter, an empty heap, and its first entry. `count()` gives
  an iterator that yields `0, 1, 2, ...`, one integer per `next(sequence)` call.
  The start entry therefore has cost 0 and sequence 0. Starting at a cell makes zero moves.
- The heap annotation describes a list of three-item tuples. Each entry has the form
  `(cost_from_start, insertion_sequence, coordinate)`. Python compares tuples from
  left to right. The smallest cost wins, then the earliest insertion wins an equal-cost
  tie. The unique sequence number keeps comparisons from reaching the coordinate.
- Line 26 records the cheapest route to the start seen so far. `best_cost` maps each
  discovered coordinate to its current accumulated cost.
- Line 27 gives the start a `None` parent, the marker for the root of the parent chain.
- Line 28 creates an empty set with `set()`. A coordinate joins `settled` when its current
  best entry is accepted for processing.
- Lines 29–30 record discovery of the start and initialize the expansion count. At this
  point the start is in the frontier and has yet to be settled or expanded.

### Lines 32–37 · Pop the minimum entry and reject stale entries

```python
while frontier:
    current_cost, _, current = heapq.heappop(frontier)
    if current_cost != best_cost[current] or current in settled:
        continue

    settled.add(current)
```

The nonempty list keeps the `while` loop running. `heappop()` removes and returns the
smallest heap tuple and restores the heap order. Tuple unpacking binds the stored
accumulated cost and coordinate to `current_cost` and `current`. The underscore is an
ordinary variable used by convention for an ignored value, here the sequence number.

Each pushed entry keeps the cost it had at insertion time. If a strictly cheaper route to
a waiting coordinate replaces its recorded cost, the method pushes a new tuple and leaves
the older tuple in the heap. That older entry is stale. On pop, `current_cost !=
best_cost[current]` detects the mismatch. The second test also rejects any entry whose
coordinate is already settled. Python `or` short-circuits when the first test succeeds.
Either rejection jumps to the next heap pop, before any event, count, or neighbor update.

An entry that passes both tests closes its coordinate by adding it to `settled`. At that
point `current_cost` is the least accumulated cost on a current frontier entry. Settlement
and expansion are separate actions because the next branch checks for the goal.

### Lines 38–45 · Check the goal and verify the path

```python
if current == maze.goal:
    events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
    path = reconstruct_path(parents, maze.start, maze.goal)
    if not path:
        raise RuntimeError("goal reached without a parent path")
    path_cost = calculate_path_cost(maze, path)
    if path_cost != current_cost:
        raise RuntimeError("reconstructed path cost differs from best cost")
```

The method reports success when it settles the goal through the same cheapest-entry
test as every other cell. Its goal event comes before any attempt to expand it.
`reconstruct_path` traces predecessors backward, then returns the reversed coordinate
tuple from start to goal. A missing goal entry would yield a falsey empty tuple and
trigger the first `RuntimeError`.

`calculate_path_cost` validates the path and adds the actual movement costs. Each step
charges its destination, including the goal when entered. The initial position costs
zero. The second `RuntimeError` flags a mismatch between that independent total and the
settled cost stored in the popped entry. Both exceptions indicate broken search
invariants.

### Lines 46–57 · Return success with statistics

```python
statistics = SearchStatistics(
    nodes_discovered=len(best_cost),
    nodes_expanded=nodes_expanded,
    path_length=len(path) - 1,
    path_cost=path_cost,
)
return SearchResult(
    found=True,
    path=path,
    statistics=statistics,
    events=tuple(events),
)
```

| Field | Meaning |
| --- | --- |
| `nodes_discovered` | `len(best_cost)` counts one dictionary key per reached coordinate, including cells waiting in the frontier. |
| `nodes_expanded` | Number of cells whose neighbors were examined. Stale pops do not reach the expansion code, and the settled goal returns early. |
| `path_length` | Number of moves, one fewer than the coordinates in `path`. |
| `path_cost` | The independently calculated cost that matched `current_cost`. |

The result packages the flag, path, measurements, and events. `tuple(events)` preserves
the log's order in an immutable sequence. `return` ends the search immediately, so any
higher-cost entries still in the heap are left unprocessed.

### Lines 59–67 · Expand and compare candidate costs

```python
events.append(SearchEvent(SearchEventType.EXPANDED, current))
nodes_expanded += 1
for neighbor in maze.get_neighbors(current):
    if neighbor in settled:
        continue
    new_cost = current_cost + maze.get_movement_cost(current, neighbor)
    previous_cost = best_cost.get(neighbor)
    if previous_cost is not None and new_cost >= previous_cost:
        continue
```

Lines 59–60 record a non-goal expansion and increment the count. The loop then visits the
walkable, in-bounds neighbors in up, right, down, left order. The first `continue` skips a
settled neighbor, whose cost and parent are final under UCS's assumptions.
[Maze neighbors](../maze/maze.py#L85-L101) · [Direction order](../maze/coordinates.py#L8-L14)

Line 64 forms a tentative accumulated cost by adding one step's cost to `current_cost`.
`get_movement_cost(current, neighbor)` verifies the move and returns the destination
cell's cost. In the other direction the movement can have a different price because it
enters a different cell. [Movement cost](../maze/maze.py#L127-L136)

Line 65 uses `dict.get()` to retrieve the previously recorded cost or `None` for an unseen
coordinate. `is not None` checks for the sentinel and distinguishes a present value of
zero. Python evaluates the right side of `and` only when a previous cost exists, so
`>=` compares integers. The second `continue` rejects equal and costlier alternatives.
Equal-cost candidates preserve the earlier parent and heap position.

### Lines 69–73 · Save an accepted route and push its entry

```python
best_cost[neighbor] = new_cost
parents[neighbor] = current
heapq.heappush(frontier, (new_cost, next(sequence), neighbor))
if previous_cost is None:
    events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))
```

The assignments install the candidate as the best known route to the neighbor, with
`current` as its predecessor. A strict improvement to a known cost is called
**relaxation**. The push saves the current cost in a tuple with a new insertion number.
It leaves any older entry in place for the pop guard to discard later. The saved
`previous_cost` still describes the state before the update. Only its `None` case emits
`DISCOVERED`, so an improvement keeps one discovery event and one dictionary key.

With the built-in `Maze`, every route entering a particular cell pays the same final
step cost. UCS settles predecessors in nondecreasing accumulated cost, so the first
candidate for a cell is already as cheap as any candidate from a later predecessor.
The improvement branch still supports more general step costs. The stale-entry test
supplies a source-dependent price to exercise that branch.
[UCS tests](../tests/test_search_ucs.py)

### Lines 75–85 · Return failure after heap exhaustion

```python
statistics = SearchStatistics(
    nodes_discovered=len(best_cost),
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

If the loop empties the heap without settling the goal, the method reports failure.
The counts still describe the explored region, and `None` marks the unavailable path
length and cost. Omitting `path` uses `SearchResult`'s default empty tuple. The result
still includes the ordered events.

## Step-by-Step Execution Example

The only high-cost cell is `A`, which costs 9 to enter. All other cells cost 1.

```text
S A G
B C D
```

```python
from maze.maze import Maze
from maze.search.ucs import UniformCostSearch

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)
result = UniformCostSearch().search(maze)
```

Initially `best_cost[S] = 0`, `parents[S] = None`, and `settled` is empty. The log
contains `DISCOVERED(S)` and the expansion count is zero. Each displayed heap entry
has the form `(cost, sequence, cell)`. Entries are shown in next-pop order to make the
priority visible. The heap starts with `[(0, 0, S)]`.

| Popped and settled | Neighbor processing and record changes | Heap afterward |
| --- | --- | --- |
| `(0, 0, S)` | Expand `S`. Insert `A` at cost 9, then `B` at cost 1. Both get parent `S`. | `[(1, 2, B), (9, 1, A)]` |
| `(1, 2, B)` | Expand `B`. Skip settled `S`, then insert `C` at cost `1 + 1 = 2` with parent `B`. | `[(2, 3, C), (9, 1, A)]` |
| `(2, 3, C)` | Expand `C`. Its route to `A` costs `2 + 9 = 11`, so keep 9. Insert `D` at cost 3 with parent `C`, then skip settled `B`. | `[(3, 4, D), (9, 1, A)]` |
| `(3, 4, D)` | Expand `D`. Insert `G` at cost 4 with parent `D`, then skip settled `C`. | `[(4, 5, G), (9, 1, A)]` |
| `(4, 5, G)` | Record `GOAL_FOUND`, reconstruct the parent chain, and return. | `[(9, 1, A)]` |

The reconstructed path is `((0, 0), (1, 0), (1, 1), (1, 2), (0, 2))`, or
`S → B → C → D → G`. Its four destination costs sum to 4, which matches the popped
cost. The two-move route via `A` costs `9 + 1 = 10`. `A` was discovered, yet it is still
waiting when the goal is settled.

| Discovered | Expanded | Path length | Path cost |
| ---: | ---: | ---: | ---: |
| 6 | 4 | 4 moves | 4 |

For an equal-cost tie, consider an open `Maze(2, 2)` with the default endpoints. From
`(0, 0)` the right and down neighbors both cost 1. They enter as
`(1, 1, (0, 1))` and `(1, 2, (1, 0))`, so the right neighbor is expanded first.
It discovers the goal at cost 2. The down neighbor offers another cost-2 route, and
the first goal parent remains in place.

## Complexity Analysis

Let `V` be the number of walkable coordinates reachable from the start, `E` the number
of directed legal moves among them, and `P` the number of heap entries pushed, including
the start. With expected constant-time hashing and unit-cost integer operations, the
time bound is `O(V + E + P log(P + 1))`. The scan of an expanded cell enumerates at most
four neighbors, and `get_movement_cost()` rechecks adjacency using the same bounded
neighborhood. At most `P` pops occur, including any stale entries. Packaging the events
and reconstructing and checking the path take at most `O(V)` time.

The maps, settled set, events, and path occupy `O(V)` space. The heap can hold up to `P`
entries, giving `O(V + P)` space beyond the input grid. For general graphs with
constant-time edge cost lookup, this style of lazy heap can push up to `1 + E` entries,
with improvements responsible for the extra entries. For the standard destination-cell
costs used here, there is at most one push per coordinate. Thus `P ≤ V` and `E ≤ 4V`
give `O(V log(V + 1))` time and `O(V)` space on this maze.

## Important Edge Cases

- **Start equals goal.** The start settles at cost 0. The path has one coordinate and
  the events are `DISCOVERED` and `GOAL_FOUND`. The statistics are `(1, 0, 0, 0)` in field order.
- **Unreachable goal.** All reachable coordinates are settled and expanded. The result
  has an empty path, `None` path metrics, and no goal event.
- **Walls.** Neighbor lookup omits wall cells. Invalid walls at the endpoints raise a
  validation error before the start is pushed.
- **Weighted cells.** The cost of a move is paid on entry. An expensive goal is charged
  on the final move, while an expensive start contributes zero at initialization.
- **Repeated or outdated entries.** Settled neighbors are skipped. Equal-cost routes
  preserve the first parent. In the stale-entry test, a neighbor initially has cost 9,
  then a source-dependent step allows a route of cost 3. The heap accepts the cost-3
  entry and later discards the cost-9 entry without recording another discovery or
  expansion. [UCS tests](../tests/test_search_ucs.py)

## Key Takeaways

UCS is Dijkstra's search with an early stop when the goal settles. On a finite graph
with fixed, nonnegative step costs, start with the known minimum cost of zero at the
start. Before any later valid pop, a hypothetical cheaper path to the popped cell
would have a first unsettled coordinate. Its already settled predecessor would have
offered an entry with cost at most the cost of that entire cheaper path, so that
entry would take priority. This makes each settled cost final and the settled goal's
path minimum-cost. The sequence numbers and parent rule make equal-cost choices
deterministic.
