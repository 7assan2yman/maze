# Greedy Best-First Search

Follow the walkthrough alongside [maze/search/greedy.py](../maze/search/greedy.py).

## Overview

Greedy Best-First Search looks for a legal path by selecting the waiting cell whose
Manhattan distance to the goal is smallest. Manhattan distance is the sum of the
absolute row and column differences. It estimates how many cardinal moves remain on
an open grid. When the estimate points along an available route, the search can reach
the goal after exploring few other cells. Walls can turn a promising direction into a
detour, and the estimate leaves out both the moves already taken and their cost. A path
found this way can have more moves or cost more than another available path.

The wrapper selects a policy for the shared engine. The engine owns the min-heap
frontier, an insertion counter, dictionaries for accumulated costs and parents, a
settled set, and an event list. It tracks weights for the returned cost while ranking
frontier entries by their estimated distance. [Shared Best-First engine](best_first.md)

## Source File Structure

- Lines 1–5 identify the module and import the input and output types and the engine.
- Lines 8–9 define the class and describe its policy.
- Lines 11–16 pass the maze and Greedy settings to the engine and return its result.
  The engine handles the search loop, success, and frontier exhaustion.

## Line-by-Line Explanation

### Line 1 · Module docstring

```python
"""Greedy Best-First Search for maze paths."""
```

The leading string describes the module and is available through its `__doc__` attribute.
It identifies which search policy callers get from this file.

### Lines 3–5 · Import the input type, engine, and result type

```python
from maze.maze import Maze
from maze.search.best_first import _best_first_search
from maze.search.result import SearchResult
```

- Line 3 brings in `Maze` for the method's parameter annotation. The maze supplies
  endpoints, neighbors, and movement costs. [Maze](../maze/maze.py)
- Line 4 binds the shared function used by both Greedy and A*. Its leading underscore
  marks it as an internal helper by Python convention. The wrapper gives that function
  a priority rule and a route-update rule. [Shared Best-First engine](best_first.md)
- Line 5 brings in the method's return type. A `SearchResult` carries the success flag,
  a path tuple, exploration statistics, and events in order. [Search result](../maze/search/result.py)

### Lines 8–9 · Define the class

```python
class GreedyBestFirstSearch:
    """Search using Manhattan distance as the sole priority."""
```

`class` defines the type that callers instantiate to select Greedy Best-First Search.
Its docstring identifies the ranking criterion. All per-run search state is created by
the delegated call.

### Lines 11–16 · Configure and return the shared search

```python
def search(self, maze: Maze) -> SearchResult:
    return _best_first_search(
        maze,
        priority=lambda g, h: h,
        relax=False,
    )
```

- **Line 11.** `def` defines the instance method. Python supplies the instance as
  `self` when a caller uses `GreedyBestFirstSearch().search(maze)`. The `Maze` parameter
  annotation and `SearchResult` return annotation match the method declared by the
  project's `SearchAlgorithm` protocol. [Search interface](../maze/search/interface.py)
- **Lines 12–13.** Python calls `_best_first_search` with the same maze instance as a
  positional argument. `return` passes the engine's result object directly to the
  caller, including its success or failure fields. Exceptions from the engine
  propagate to the caller.
- **Line 14.** `priority=` names a keyword argument. `lambda g, h: h` creates a function
  with two parameters and the single expression `h` as its return value. `g` is the
  accumulated cost of the candidate route from the start, and `h` is the Manhattan
  distance from its endpoint to the goal. The engine supplies both. Greedy accepts
  `g` to match that callback interface and leaves it unused in the expression.
- **Line 15.** `relax=False` passes a Boolean that tells the engine to keep the first
  route to each discovered coordinate. Even a later strictly cheaper candidate for a
  waiting cell leaves its stored parent and cost in place.
- **Line 16.** The closing parenthesis ends the call. Both keyword arguments are
  required by the engine, whose signature declares them keyword-only.

The resulting evaluation rule for a candidate at cell `n` is

```text
f(n) = h(n)
```

The engine checks that the input is a `Maze` with valid, walkable endpoints, then seeds
a heap and selects the smallest priority. Equal priorities follow insertion order. The
first heap entry for a coordinate generates `DISCOVERED`. An accepted non-goal entry generates
`EXPANDED` when neighbor processing begins. When the goal is selected, the engine emits
`GOAL_FOUND`, follows parents to build the path, and checks that its destination-cell
costs add up to the accumulated cost stored for the goal. An exhausted frontier yields a
failure result with exploration counts. [Shared Best-First engine](best_first.md)

## Step-by-Step Execution Example

In this two-row maze, `A` costs 9 to enter and all other cells cost 1. The goal is at
the upper right.

```text
S A G
B C D
```

```python
from maze.maze import Maze
from maze.search.greedy import GreedyBestFirstSearch

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)
result = GreedyBestFirstSearch().search(maze)
```

The engine starts with `best_cost[S] = 0`, `parents[S] = None`, and an empty settled set.
`DISCOVERED(S)` is the only initial event. A tuple is shown as
`(priority, sequence, g, cell)`, with heap entries displayed in next-pop order.
The initial heap is `[(2, 0, 0, S)]` because the start has `h = 2`.

| Current | Neighbor processing and updates | Heap afterward |
| --- | --- | --- |
| `S` | Discover `A` to the right (`g = 9`, `h = 1`), then `B` below (`g = 1`, `h = 3`). Set both parents to `S`. | `[(1, 1, 9, A), (3, 2, 1, B)]` |
| `A` | Discover `G` to the right (`g = 10`, `h = 0`), then `C` below (`g = 10`, `h = 2`). Set both parents to `A`. Skip settled `S` to the left. | `[(0, 3, 10, G), (2, 4, 10, C), (3, 2, 1, B)]` |
| `G` | The engine settles `G`, records `GOAL_FOUND`, and reconstructs the path. | `[(2, 4, 10, C), (3, 2, 1, B)]` |

The parent chain yields `S → A → G`, or `((0, 0), (0, 1), (0, 2))`, at a verified
cost of `9 + 1 = 10`. The bottom route `S → B → C → D → G` costs 4, but `B`'s larger
Manhattan distance keeps it in the heap when the goal is selected.

| Discovered | Expanded | Path length | Path cost |
| ---: | ---: | ---: | ---: |
| 5 | 2 | 2 moves | 10 |

The discovered count includes `S`, `A`, `B`, `G`, and `C`. Only `S` and `A` start
neighbor exploration. To see a tie, use the default `Maze(2, 2)`. The right and down
neighbors of the start both have `h = 1`. Right is inserted first and its expansion
discovers the goal at `h = 0`, ahead of the waiting down neighbor.

## Complexity Analysis

Let `V` be the number of walkable coordinates reachable from the start and `E` the number
of directed legal moves among them. The wrapper does constant work to create and pass
the callback. The engine inspects a coordinate's neighbor list at most once and, with
relaxation disabled, pushes at most one entry for each coordinate. Expected
constant-time dictionary and set operations, constant-time movement cost and heuristic
calculations on this four-neighbor grid, and logarithmic heap operations give a time
bound of `O(V + E + V log(V + 1))`. Here `E ≤ 4V`, so the time bound reduces to
`O(V log(V + 1))`, treating integer operations as constant time.

The heap, dictionaries, settled set, event log, and reconstructed path together use
`O(V)` space beyond the input grid. A tree search can queue different walks to the
same location. The first-discovery rule here limits each coordinate to a single
heap entry, and the engine only needs to explore until it selects the goal.

## Important Edge Cases

- **Start equals goal.** The initial entry is selected with a zero heuristic and zero
  accumulated cost. The one-coordinate path has statistics `(1, 0, 0, 0)` in field order
  and the events `DISCOVERED` then `GOAL_FOUND`.
- **Unreachable goal.** The engine can exhaust all reachable coordinates because it keeps
  alternate frontier entries after each choice. The failure result has an empty path and
  `None` for both solution metrics.
- **Walls.** The maze's neighbor lookup removes illegal moves. Manhattan distance still
  measures the same row and column displacement, so the engine may explore dead ends
  or eventually follow a detour that increases the distance estimate.
- **Weighted cells.** With fixed walls and endpoints, changing positive cell costs leaves
  the priority rule and first-discovery decisions governed by Manhattan distance and
  insertion order. The engine still tracks and reports the actual route cost.
- **Repeated coordinates.** A settled neighbor is skipped. An already discovered
  neighbor still in the heap keeps the cost and parent from its first insertion.

## Key Takeaways

The wrapper expresses Greedy's policy in one function call. The engine uses Manhattan
distance to choose the next cell and preserves each first discovery. The returned cost
describes that chosen route, which can be more expensive than another legal path.
