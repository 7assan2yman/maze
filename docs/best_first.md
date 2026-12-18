# Shared Best-First Search

Follow the walkthrough alongside [maze/search/best_first.py](../maze/search/best_first.py).

## Overview

This module provides the implementation used by two search strategies in the Maze
project. The engine keeps candidates in a min-heap and uses a caller-supplied function
to assign priority. In the heap, `g` is the accumulated cost of a route and `h` is the
Manhattan distance from its endpoint to the goal.

| Caller | Priority | Updates to an already discovered, unsettled cell | Guarantee on this maze |
| --- | --- | --- | --- |
| [Greedy Best-First Search](greedy.md) | `h` | Keeps the first route. | Finds a path when one is reachable. The path can be suboptimal. |
| [A*](astar.md) | `g + h` | Accepts a strictly lower `g`. | Finds a minimum-cost path when the goal is reachable. |

Both policies track the cost of entering each weighted cell. Greedy uses it to report
the selected path's cost. A* also uses it for frontier order and cost relaxation.
The engine shares the neighbor, heap, parent, event, and result handling across the
two wrappers. Its main data structures are a heap list, an insertion counter, cost
and parent dictionaries, a settled set, and an event list.

## Source File Structure

- Lines 1–14 introduce the module and import the heap and shared search helpers.
- Lines 17–19 define the Manhattan distance helper.
- Lines 22–43 define the policy parameters, validate the maze, and initialize the search.
- Lines 45–70 filter heap entries, settle coordinates, and return a verified result on success.
- Lines 72–97 process neighbors and push accepted routes.
- Lines 99–109 return an unsuccessful result when the heap empties.

## Line-by-Line Explanation

### Lines 1–5 · Module and standard-library imports

```python
"""Shared heap-based best-first maze search."""

import heapq
from collections.abc import Callable
from itertools import count
```

The leading string is the module docstring. `heapq` provides operations on a list-backed
binary min-heap. Its root holds the smallest entry, and inserting or removing an entry
restores the heap ordering. `Callable` describes the function the caller supplies.
`count` supplies the sequence of unique integers used to order equal-priority entries.

### Lines 7–14 · Maze types and shared helpers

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

- Lines 7–8 import the zero-based `(row, column)` tuple alias and the maze class
  that supplies positions, legal neighbors, and move costs.
  [Coordinates](../maze/coordinates.py) · [Maze](../maze/maze.py)
- Line 9 imports the helper that validates and totals a reconstructed path's movement
  costs. [Path cost](../maze/search/cost.py)
- Line 10 imports the type of one event record and the enum used to label it.
  [Search events](../maze/search/events.py)
- Line 11 imports the function that builds the ordered path from predecessor links.
  [Path reconstruction](../maze/search/path.py)
- Lines 12–13 import the immutable outcome and statistics records.
  [Search result](../maze/search/result.py) · [Search statistics](../maze/search/statistics.py)
- Line 14 imports the check for well-formed, walkable endpoints on a maze.
  [Endpoint validation](../maze/search/validation.py)

### Lines 17–19 · Compute Manhattan distance

```python
def _manhattan_distance(position: Coordinate, goal: Coordinate) -> int:
    """Return the number of grid steps between two coordinates."""
    return abs(position[0] - goal[0]) + abs(position[1] - goal[1])
```

The leading underscore signals an internal helper by convention. The signature annotates
two coordinate arguments and an integer result. Index `0` selects a row and index `1`
selects a column. For each axis, subtraction measures the displacement and `abs()` makes
it nonnegative. The sum is the number of cardinal moves needed to cover those offsets
on an unobstructed grid, and it is zero at the goal. The calculation uses only the two
coordinates, so obstacles and cell prices can make the true remaining cost higher.

### Lines 22–33 · Declare the policy and validate the maze

```python
def _best_first_search(
    maze: Maze,
    *,
    priority: Callable[[int, int], int],
    relax: bool,
) -> SearchResult:
    """Search with a priority over accumulated cost and Manhattan distance.

    Settled nodes stay closed. With relaxation, this assumes positive movement
    costs and a consistent heuristic, as in the intended g + Manhattan policy.
    """
    validate_search_endpoints(maze)
```

- Lines 22–24 declare the engine function. The bare `*` makes every parameter that
  follows keyword-only. The wrappers can pass the maze by position and must name
  `priority` and `relax`. This makes each policy setting visible at the call site.
- Line 25 annotates the callback as `Callable[[int, int], int]`. The inner list describes
  two integer parameter types, in the order `g` and `h`, and the final `int` is its result
  type. The engine prefers smaller returned values. The wrappers use `lambda` expressions
  to supply small functions with the required signature.
- Line 26 annotates a Boolean switch controlling whether a previously discovered route
  may be replaced. Line 27 annotates the outcome as `SearchResult`.
- Lines 28–32 describe the function's contract. The loop has a closed set. For the A*
  policy, its ability to finalize a minimum cost depends on the movement costs and
  heuristic satisfying the stated assumptions.
- Line 33 runs the endpoint check before searching. The helper raises `TypeError` for
  an input outside the `Maze` type and calls `get_cell()` for each endpoint. Malformed
  coordinates raise `TypeError`, out-of-bounds coordinates raise `IndexError`, and an
  endpoint wall raises `ValueError`.
  This establishes that the start and goal are legal cells, while reachability is
  determined by the search.

### Lines 35–43 · Seed the heap and records with the start

```python
sequence = count()
frontier: list[tuple[int, int, int, Coordinate]] = []
start_h = _manhattan_distance(maze.start, maze.goal)
heapq.heappush(frontier, (priority(0, start_h), next(sequence), 0, maze.start))
best_cost: dict[Coordinate, int] = {maze.start: 0}
parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
settled: set[Coordinate] = set()
events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
nodes_expanded = 0
```

- Lines 35–36 set up a fresh `count()` iterator and an empty heap list. Each
  `next(sequence)` yields a new integer beginning at zero. The list's annotation
  describes four-field tuples, with three integer fields followed by a coordinate.
- Lines 37–38 compute the start's heuristic `start_h` and push the first entry.
  The engine calls `priority(0, start_h)` since the initial route has cost zero.
  Its sequence is zero, its stored `g` is zero, and its cell is the start.
- Line 39 seeds `best_cost`, whose keys are the discovered coordinates. Its values
  are the costs of the currently recorded routes. For Greedy this means the first
  recorded cost, while A* can lower it before settlement.
- Line 40 gives the start a `None` predecessor. The parent and cost records belong to
  the same route.
- Line 41 makes an empty set for accepted coordinates that are closed to further
  updates. Lines 42–43 record the start's `DISCOVERED` event and begin with no expansions.

### Lines 45–50 · Pop an entry, skip invalid picks, and settle the current cell

```python
while frontier:
    _, _, current_g, current = heapq.heappop(frontier)
    if current_g != best_cost[current] or current in settled:
        continue

    settled.add(current)
```

The `while` condition is true while the heap list contains entries. `heappop()` removes
the smallest tuple. Tuple unpacking keeps the stored route cost and coordinate as
`current_g` and `current`. The two `_` targets ignore the priority and sequence, which
have already served their purpose in choosing the entry.

Improving a discovered route can leave an older tuple for the same coordinate in
the heap. Its recorded `current_g` then differs from `best_cost[current]`, so it is
stale. The dictionary already has the key because the engine records every pushed
coordinate. If the cost matches, the `or` guard also checks whether the coordinate
has been settled. `continue` skips either rejected entry without updating any search
records. An accepted pop adds `current` to `settled` and fixes its recorded route.

### Lines 51–58 · Detect the goal and validate the reconstructed path

```python
if current == maze.goal:
    events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
    path = reconstruct_path(parents, maze.start, maze.goal)
    if not path:
        raise RuntimeError("goal reached without a parent path")
    path_cost = calculate_path_cost(maze, path)
    if path_cost != current_g:
        raise RuntimeError("reconstructed path cost differs from best cost")
```

When the accepted coordinate equals the goal, the engine logs `GOAL_FOUND`. This
happens after settlement and before any goal expansion. `reconstruct_path` follows
the predecessor dictionary from goal to start, then reverses the collected coordinates
into a tuple. `if not path` catches an empty tuple from a missing goal entry and raises
an invariant error. The helper itself checks for other invalid parent chains.

`calculate_path_cost` checks walkability and legal moves and sums the destination costs.
The initial cell contributes zero. A goal reached by moving contributes its normal cell
cost. The second `raise RuntimeError` stops the search if this independent sum differs
from the popped `g`, catching a discrepancy between the reported route and heap state
for either policy.

### Lines 59–70 · Build and return the success record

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

| Field | Value recorded |
| --- | --- |
| `nodes_discovered` | `len(best_cost)`, the number of distinct coordinates for which a route was accepted. Waiting cells count once even if their heap entries were replaced. |
| `nodes_expanded` | The number of `EXPANDED` events, each for a non-goal cell whose neighbor exploration began. On success the settled set includes one additional coordinate, the goal. |
| `path_length` | Number of moves in the reconstructed route, calculated by subtracting one from its coordinate count. |
| `path_cost` | The independently computed total that matched the goal entry's `g`. |

The result bundles the Boolean outcome, path, measurements, and events. `tuple(events)`
preserves event order in an immutable sequence. `return` exits the search immediately.
Waiting entries may remain in the heap, and the solution contains only the coordinates
along the chosen parent chain.

### Lines 72–78 · Expand a non-goal cell and evaluate a move

```python
events.append(SearchEvent(SearchEventType.EXPANDED, current))
nodes_expanded += 1
for neighbor in maze.get_neighbors(current):
    if neighbor in settled:
        continue
    candidate_g = current_g + maze.get_movement_cost(current, neighbor)
    previous_g = best_cost.get(neighbor)
```

The event and counter record that the current cell is being expanded. Its legal
neighbors come from `Maze.get_neighbors()` in up, right, down, left order, skipping
walls and out-of-bounds positions. The `for` loop tries them in that order.
[Maze neighbors](../maze/maze.py#L85-L101) · [Direction order](../maze/coordinates.py#L8-L14)

Lines 75–76 skip a settled neighbor for either policy. For an unsettled neighbor,
line 77 adds the cost of this legal move to the current route's cost. The maze
validates adjacency and charges the destination cell. Both policies calculate this
candidate even if it will be rejected by the next guard. Line 78 uses `dict.get()` to
obtain the saved cost, with `None` as the default for an unseen neighbor.
[Movement cost](../maze/maze.py#L127-L136)

### Lines 79–82 · Apply the relaxation rule

```python
if previous_g is not None and (
    not relax or candidate_g >= previous_g
):
    continue
```

`previous_g is not None` tells whether a route is already recorded. Python evaluates the
parenthesized condition only if that outer test is true, so `>=` compares two costs.
`not relax` is true for Greedy and short-circuits the `or`. A* has `relax=True`, so the
`>=` comparison rejects a candidate that is equal to or costlier than the recorded route.
`continue` goes straight to the next neighbor when the overall test is true.

| Candidate for a neighbor outside `settled` | Greedy with `relax=False` | A* with `relax=True` |
| --- | --- | --- |
| First route, `previous_g is None` | Accept | Accept |
| Lower cost than `previous_g` | Keep the first route | Accept and replace its cost and parent |
| Equal or higher cost | Keep the first route | Keep the recorded route |

### Lines 84–86 · Store the accepted route and compute its heuristic

```python
best_cost[neighbor] = candidate_g
parents[neighbor] = current
neighbor_h = _manhattan_distance(neighbor, maze.goal)
```

The dictionary assignments install the candidate cost and the matching predecessor.
They either add a discovery or replace the previous route to an unsettled coordinate.
The parent is the just-settled cell, whose own route is fixed. Only after acceptance
does the engine compute `neighbor_h` for the new heap entry.

### Lines 87–97 · Insert the entry and log first discovery

```python
heapq.heappush(
    frontier,
    (
        priority(candidate_g, neighbor_h),
        next(sequence),
        candidate_g,
        neighbor,
    ),
)
if previous_g is None:
    events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))
```

`heappush()` inserts a tuple into `frontier` and restores the min-heap ordering.
Python compares the tuples from left to right, so the field order has a direct
effect on which entry the engine processes.

| Tuple field | Role |
| --- | --- |
| `priority(candidate_g, neighbor_h)` | Primary heap key. The callback returns `h` for Greedy or `g + h` for A*. |
| `next(sequence)` | Unique insertion number. Among equal priorities, the earlier push is selected first. |
| `candidate_g` | Snapshot of the route's cost at insertion. The pop guard uses it to detect stale entries and the expansion uses it to price extensions. |
| `neighbor` | The coordinate to process if this entry is accepted. |

The unique second field resolves ties before the comparison reaches the cost or the
coordinate. When a route improves, the new entry coexists with the older entry until
a pop discards it or the search ends. Lines 96–97 use the saved lookup from before
the assignment. Only a coordinate with no previous cost emits `DISCOVERED`. A cost
improvement changes the stored route and heap contents while keeping the discovery
count the same.

### Lines 99–109 · Return when the goal was unreachable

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

Loop exhaustion means there is no waiting entry left to process and the goal has yet
to be reached. The result uses its default empty path tuple, preserves the discovery
and expansion totals, and uses `None` for both solution-specific measurements. The
ordered event tuple still describes all exploration.

## Step-by-Step Execution Example

Run both policies on this same grid. `A` costs 9 to enter and all other cells cost 1.

```text
S A G
B C D
```

```python
from maze.maze import Maze
from maze.search.best_first import _best_first_search

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)

greedy = _best_first_search(maze, priority=lambda g, h: h, relax=False)
astar = _best_first_search(maze, priority=lambda g, h: g + h, relax=True)
```

In both runs `best_cost[S] = 0`, `parents[S] = None`, and `settled` is empty at the start.
The log starts with `DISCOVERED(S)` and zero expansions. The Manhattan values for
`S, A, G, B, C, D` are `2, 1, 0, 3, 2, 1`. The tables list the current
`(priority, sequence, g, cell)` entries in next-pop order.

### Greedy with `priority=lambda g, h: h` and `relax=False`

The initial heap is `[(2, 0, 0, S)]`. Each accepted pop settles its cell, and each
non-goal row below records one expansion.

| Popped | Neighbor processing and updates | Heap afterward |
| --- | --- | --- |
| `(2, 0, 0, S)` | Insert `A` to the right at `g = 9` and `h = 1`. Then insert `B` below at `g = 1` and `h = 3`. Both get parent `S`. | `[(1, 1, 9, A), (3, 2, 1, B)]` |
| `(1, 1, 9, A)` | Insert `G` and `C` with `g = 10` and parent `A`, in right-then-down order. Their heuristics are 0 and 2. Skip settled `S` on the left. | `[(0, 3, 10, G), (2, 4, 10, C), (3, 2, 1, B)]` |
| `(0, 3, 10, G)` | Emit `GOAL_FOUND` and reconstruct `S → A → G`. | `[(2, 4, 10, C), (3, 2, 1, B)]` |

The path is `((0, 0), (0, 1), (0, 2))`, and the cost check sums `9 + 1 = 10`.
Both `B` and `C` are discovered and waiting at return. `D` is still undiscovered.

### A* with `priority=lambda g, h: g + h` and `relax=True`

The initial heap is also `[(2, 0, 0, S)]`. After expanding `S`, the lower accumulated
cost makes `B`'s combined priority smaller than `A`'s.

| Popped | Neighbor processing and updates | Heap afterward |
| --- | --- | --- |
| `(2, 0, 0, S)` | Insert `A` at `f = 9 + 1 = 10` and then `B` at `f = 1 + 3 = 4`. Both get parent `S`. | `[(4, 2, 1, B), (10, 1, 9, A)]` |
| `(4, 2, 1, B)` | Skip settled `S` above. Insert `C` to the right at `g = 2` and `h = 2` with parent `B`. | `[(4, 3, 2, C), (10, 1, 9, A)]` |
| `(4, 3, 2, C)` | The candidate for `A` above has `g = 11`, so keep its cost of 9. Insert `D` to the right at `g = 3` and `h = 1` with parent `C`. Skip settled `B` on the left. | `[(4, 4, 3, D), (10, 1, 9, A)]` |
| `(4, 4, 3, D)` | Insert `G` above at `g = 4` and `h = 0` with parent `D`. Skip settled `C` on the left. | `[(4, 5, 4, G), (10, 1, 9, A)]` |
| `(4, 5, 4, G)` | Emit `GOAL_FOUND` and reconstruct `S → B → C → D → G`. | `[(10, 1, 9, A)]` |

The path is `((0, 0), (1, 0), (1, 1), (1, 2), (0, 2))`. Its four unit-cost moves
match the popped `g = 4`. `A` is discovered during the start's expansion and is still
waiting at return.

| Policy | Discovered | Expanded | Path length | Path cost |
| --- | ---: | ---: | ---: | ---: |
| Greedy | 5 | 2 | 2 moves | 10 |
| A* | 6 | 4 | 4 moves | 4 |

### Equal priorities and a strict improvement

For ties, consider a default `Maze(2, 2)` with unit costs and the goal at `(1, 1)`.
The start inserts right with sequence 1 and down with sequence 2. Both neighbors
have equal priority within each policy, so right is processed first. Right inserts
the goal with sequence 3. Its `h = 0` lets Greedy select it next. In A* its `f = 2`
ties the down entry, so the down neighbor is expanded before the goal.

For an A* improvement, return to the two-row example and change `A` to cost 2 and
`G` to cost 6. A* now expands `A` before `B` because `A` has `f = 3` and `B` has
`f = 4`. `A` inserts `G` at `g = 8` and `C` with tuple `(5, 4, 3, C)`.
`B` then offers `C` at `g = 2`, so the engine updates `parents[C]` to `B` and pushes
`(4, 5, 2, C)`. The two entries for `C` share a coordinate and only the second
matches the best known cost. After expanding `C` through that second entry and then
expanding `D`, the engine pops the old `C` entry, skips it, and settles `G` at cost 8.
There is one discovery and one expansion for `C`. The final path still goes via
`A`, and the four statistics are `(6, 5, 2, 8)` in field order.

## Complexity Analysis

Let `V` count reachable walkable cells, `E` count directed legal moves among them,
and `P` count heap insertions including the start and any improvements. Each accepted
expansion scans its outgoing moves once. With expected constant-time hashing and
unit-cost integer arithmetic, the running time for the supplied policies is
`O(V + E + P log(P + 1))`. The neighbor and movement-cost queries are bounded by
the grid's four directions, Manhattan distance and both callbacks take constant time
under these assumptions, and each heap operation takes at most `O(log(P + 1))`.
Path reconstruction, cost validation, and result packaging take at most `O(V)` time.

Greedy inserts at most one tuple per coordinate, so `P ≤ V`. With A* relaxation,
each scanned move can cause at most one insertion, so `P ≤ 1 + E`. A general
graph using this lazy insertion approach can keep more heap entries than vertices.
On this grid `E ≤ 4V`, so both policies have a worst-case bound of
`O(V log(V + 1))` time and `O(V)` space beyond the input grid. The space includes the
maps, settled set, heap entries, events, and returned path. A best-first tree search
could keep separate routes to one cell. Here the coordinate records bound the work
even when routes intersect.

## Important Edge Cases

- **Start equals goal.** The first entry is accepted at `g = h = 0` for both policies.
  The result contains one coordinate with `DISCOVERED` and `GOAL_FOUND`, and
  statistics `(1, 0, 0, 0)` in field order.
- **Unreachable goal.** All reachable cells are expanded and the heap empties.
  The result has an empty path, equal discovery and expansion counts, and `None`
  for both solution metrics.
- **Walls.** Neighbor generation filters wall cells. A wall at either endpoint
  fails validation. Obstacles may make the actual remaining distance exceed the
  Manhattan estimate.
- **Weighted cells.** Both policies use the destination cost for every eligible
  move and verify the final route's accumulated cost. The starting position is free.
- **Repeated cells and ties.** Settled cells are skipped. Greedy preserves a
  discovered cell's first route and A* accepts only a strictly lower cost.
  Equal heap priorities use the insertion sequence, so they follow the order of
  accepted pushes, including any later improvement.
- **Closed-set assumptions.** For a maze move `u → v` of cost `c(u, v)`, Manhattan
  distance satisfies `h(u) ≤ c(u, v) + h(v)` because movement is cardinal and
  `c(u, v) ≥ 1`. With `g + h` and relaxation, this consistency makes a settled
  cost final, as in Dijkstra's algorithm on nonnegative adjusted edge weights.
  An arbitrary priority callback or inconsistent heuristic may require reopening
  closed cells to obtain an optimal result. Greedy uses closure to avoid revisits
  and may settle a cell via a suboptimal route. [A* optimality](astar.md#why-manhattan-distance-supports-optimality-here)

## Key Takeaways

The priority callback chooses which waiting entry leads the search, and `relax` decides
whether a waiting cell's recorded route may improve. Keeping those choices in the
wrappers lets both algorithms use one heap, event, and path-management loop. The
settlement and stale-entry checks keep those records coherent as entries are processed.
