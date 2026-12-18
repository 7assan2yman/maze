# A* Search

Follow the walkthrough alongside [maze/search/astar.py](../maze/search/astar.py).

## Overview

A* finds a minimum-cost path from the start to the goal in this maze. It ranks each
candidate by its accumulated movement cost plus a lower bound on the cost still needed
to reach the goal. The accumulated part uses the cell weights, so the method can
choose a longer path that costs less. The lower bound is Manhattan distance, which
fits the project's four-direction movement and positive integer entry costs.

The wrapper configures a shared engine. That engine uses a min-heap with an insertion
counter, dictionaries for best known costs and parents, a settled set, and a list of
events. Strictly cheaper routes may update a cell while it is still waiting in the heap.
[Shared Best-First engine](best_first.md)

## Source File Structure

- Lines 1–5 identify the module and import the maze, shared engine, and result type.
- Lines 8–9 define the class that exposes A* to callers.
- Lines 11–16 define its method and delegate to the engine with a cost-plus-distance
  priority and relaxation enabled. The engine owns the loop and the success and
  failure returns.

## Line-by-Line Explanation

### Line 1 · Module docstring

```python
"""A* Search for minimum-cost maze paths."""
```

The first string is the module docstring. It identifies the algorithm and the quantity
it minimizes, the movement cost of the returned path.

### Lines 3–5 · Import the maze type, engine, and result type

```python
from maze.maze import Maze
from maze.search.best_first import _best_first_search
from maze.search.result import SearchResult
```

- Line 3 brings in the `Maze` type used in the method signature. It provides the
  endpoints, neighbor queries, and movement costs used during the search.
  [Maze](../maze/maze.py)
- Line 4 imports the shared function that manages the heap and finds the path. Its
  leading underscore marks it as an internal helper by convention. A* and Greedy
  both call it with their own settings. [Shared Best-First engine](best_first.md)
- Line 5 imports `SearchResult` for the return annotation. The record contains
  `found`, a path tuple, statistics, and an ordered event tuple.
  [Search result](../maze/search/result.py)

### Lines 8–9 · Define the class

```python
class AStarSearch:
    """Find minimum-cost paths using accumulated cost and Manhattan distance."""
```

The class gives callers an A* implementation they can instantiate and pass around.
The docstring names both inputs to its ranking rule. The engine allocates fresh
search state on every call.

### Lines 11–16 · Select the A* priority and enable relaxation

```python
def search(self, maze: Maze) -> SearchResult:
    return _best_first_search(
        maze,
        priority=lambda g, h: g + h,
        relax=True,
    )
```

- **Line 11.** `def` defines an instance method and `self` receives the algorithm
  instance. The `maze: Maze` and `-> SearchResult` annotations match the structural
  `SearchAlgorithm` protocol. [Search interface](../maze/search/interface.py)
- **Lines 12–13.** The method passes `maze` as the engine's positional argument.
  `return` gives the engine's resulting object directly to the caller. Success,
  failure, and any raised exceptions come from the delegated search.
- **Line 14.** `lambda g, h: g + h` is a two-argument function whose result is the
  expression after the colon. The engine calls it with the candidate's accumulated
  cost `g` and Manhattan distance `h`. Here `g` adds each entered cell's cost from
  the start, and `h` adds the absolute row and column differences to the goal.
  The sum is the priority of that heap entry.
- **Line 15.** `relax=True` lets the engine replace a waiting cell's cost and parent
  when it finds a strictly cheaper route. Relaxation inserts a fresh heap entry
  with the smaller `g` and therefore a smaller priority for that same cell. The
  engine recognizes the older entry by its out-of-date cost if it is popped later.
- **Line 16.** The closing parenthesis ends the call. `priority` and `relax` are named
  arguments because the engine declares them keyword-only.

Written for a candidate route ending at `n`, the evaluation rule is

```text
f(n) = g(n) + h(n)
```

The engine checks for a `Maze` with valid, walkable endpoints, discovers the start at
`g = 0`, and chooses the smallest `f` on each valid heap pop. An insertion sequence resolves equal priorities.
It emits `DISCOVERED` for first insertions and `EXPANDED` when an accepted non-goal cell's
neighbor exploration begins. A valid pop of the goal closes that cell, emits `GOAL_FOUND`,
and triggers path reconstruction and cost validation. Frontier exhaustion returns an
empty path and the exploration counts. [Shared Best-First engine](best_first.md)

#### Why Manhattan distance supports optimality here

- **Admissibility.** At least `h(n)` cardinal steps are needed to cover the row and
  column displacement to the goal. Walls can require extra moves. Every legal step
  costs at least 1, so `h(n)` is at most the true cheapest remaining cost, with
  `h(goal) = 0`. [Directions](../maze/coordinates.py) · [Cell costs](../maze/cell.py)
- **Consistency.** Across a legal move from `u` to `v`, Manhattan distance can
  decrease by at most one. With `c(u, v)` denoting the cost of entering `v`, this
  gives `h(u) ≤ c(u, v) + h(v)`. Along an extended route the value of `g + h`
  therefore cannot decrease. [Movement cost](../maze/maze.py#L127-L136)

Equivalently, assign each move the adjusted weight `c(u, v) + h(v) - h(u)`. Consistency
makes that weight nonnegative. The adjusted cost along a route to `n` is
`g(n) + h(n) - h(start)`, which has the same ordering as `f(n)`. With strict
relaxation, selecting a valid minimum-priority entry is Dijkstra's settlement rule
on those adjusted weights. For a fixed endpoint the adjustment is the same for
every route, so the first settlement of the goal gives minimum original movement cost.
This is why the engine can keep settled cells closed under the project's movement
rules.

UCS chooses by `g` alone and also minimizes total cost. Greedy chooses by `h` alone
and keeps first-discovered parents, which may lead to a more costly route. A* uses
both terms, so its ordering and its equal-cost path choices can differ from UCS.
[Uniform-Cost Search](ucs.md) · [Greedy Best-First Search](greedy.md)

## Step-by-Step Execution Example

Only `A` has a high entry cost of 9. All other cells cost 1.

```text
S A G
B C D
```

```python
from maze.maze import Maze
from maze.search.astar import AStarSearch

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)
result = AStarSearch().search(maze)
```

The engine starts with `best_cost[S] = 0`, `parents[S] = None`, an empty settled set,
and one `DISCOVERED` event for `S`. The heap starts with `[(2, 0, 0, S)]` since
`0 + h(S) = 2`. The tuples below are `(f, sequence, g, cell)`, shown in next-pop
order.

| Current | Neighbor processing and record changes | Heap afterward |
| --- | --- | --- |
| `S` | Discover `A` to the right at `g + h = 9 + 1 = 10`, then `B` below at `1 + 3 = 4`. Both get parent `S`. | `[(4, 2, 1, B), (10, 1, 9, A)]` |
| `B` | Skip settled `S` above. Discover `C` to the right at `2 + 2 = 4` with parent `B`. | `[(4, 3, 2, C), (10, 1, 9, A)]` |
| `C` | A move up to `A` would cost `2 + 9 = 11` so keep its recorded `g = 9`. Discover `D` to the right at `3 + 1 = 4` with parent `C`. Skip settled `B` to the left. | `[(4, 4, 3, D), (10, 1, 9, A)]` |
| `D` | Discover `G` above at `4 + 0 = 4` with parent `D`. Skip settled `C` to the left. | `[(4, 5, 4, G), (10, 1, 9, A)]` |
| `G` | Emit `GOAL_FOUND` and follow parents back through `D`, `C`, and `B` to `S`. | `[(10, 1, 9, A)]` |

The resulting path is `S → B → C → D → G`, or `((0, 0), (1, 0), (1, 1), (1, 2), (0, 2))`.
The path cost check sums four unit-cost moves. The discovered count includes `A`,
which is still waiting. Only `S`, `B`, `C`, and `D` are expanded.

| Discovered | Expanded | Path length | Path cost |
| ---: | ---: | ---: | ---: |
| 6 | 4 | 4 moves | 4 |

In this example UCS also expands those four cells and returns the same path. Greedy
expands `S` and `A` and returns the route of cost 10.

Two small variations illustrate the queue rules. In a default `Maze(2, 2)`, the
right and down neighbors enter in that order with `f = 2`. The right neighbor
discovers the goal, also with `f = 2`, so the earlier down entry is processed before
the goal. For a strict improvement in the two-row example above, change `A` to cost
2 and `G` to cost 6. The route via `A` offers `C` at `g = 3`. The later expansion of
`B` lowers `C` to `g = 2`, so `C`'s parent changes to `B` and its new entry is popped
first. [Shared engine traces](best_first.md#step-by-step-execution-example)

## Complexity Analysis

Let `V` count walkable cells reachable from the start, `E` count directed legal moves
among them, and `P` count pushes, including the start, first discoveries, and strict
improvements. Creating the callback takes constant time. The delegated search takes
`O(V + E + P log(P + 1))` time under expected constant-time hashing and unit-cost
integer operations. Each cell expands at most once. The degree bound makes step cost
and neighbor queries constant time, and computing Manhattan distance also takes
constant time under those assumptions. Each heap push or pop costs at most
`O(log(P + 1))`. Path and event processing cost at most `O(V)`.

In this grid each scanned directed move can cause at most one push, so `P ≤ 1 + E`
and `E ≤ 4V`. Worst-case time is `O(V log(V + 1))` and space beyond the input grid
is `O(V + P) = O(V)`, including stale entries, the event log, and the returned path.
These bounds count unique cells and scanned moves, even when different routes reach
the same coordinate.

## Important Edge Cases

- **Start equals goal.** The start's sole entry has `g = h = 0`. The path contains
  the start only, with `DISCOVERED` and `GOAL_FOUND` and statistics `(1, 0, 0, 0)`
  in field order.
- **Unreachable goal.** The engine eventually exhausts its heap. It returns
  `found=False`, an empty path, discovery and expansion counts, and two `None`
  solution metrics.
- **Walls.** Walls remove legal moves and may force the path to move initially away
  from the goal. The Manhattan lower bound still applies to the remaining routes.
- **Weighted cells.** Accumulated cost starts at zero and charges the destination
  of each move. A high goal cost contributes on entry even though `h(goal) = 0`.
- **Repeated coordinates.** A settled cell stays closed. A waiting cell changes
  parent only on a strict improvement. Equal-cost alternatives keep the current
  parent, and stale heap entries produce no additional discovery or expansion.

## Key Takeaways

A* uses actual entry costs for the traveled part and Manhattan distance to bound the
remaining part. Relaxation keeps the cheapest known route to a waiting cell. Consistency
makes each settled cost final, which gives the goal its minimum-cost path.
