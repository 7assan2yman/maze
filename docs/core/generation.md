# Random Maze Generation

Follow the walkthrough alongside [maze/generation.py](../../maze/generation.py).

## Overview

`generate_maze()` returns a new `Maze` with the requested dimensions and the default
corner endpoints. It starts with an open grid, uses randomized depth-first exploration
to find a start-to-goal route, and keeps the cells of that route walkable. It samples
walls among the other cells and then optionally assigns entry costs to walkable
cells. A seed can reproduce both the wall layout and the weights.

The generator configures a maze through `set_wall()` and `set_cost()`, so every entry
remains a validated `Cell`. Search algorithms can consume the result through the
ordinary maze API. The window also calls this generator to create the maze from its
settings. [Maze](maze.md) · [Cell](cell.md) · [Generation integration tests](../../tests/test_generation_integration.py)

### Parameters

| Parameter | Default | Meaning and accepted values |
| --- | --- | --- |
| `rows` | Required | Height of the grid. The maze constructor requires a positive integer and excludes Booleans. |
| `cols` | Required | Width of the grid. The same dimension checks apply. |
| `wall_probability` | `0.3` | Chance evaluated per cell outside the protected route. Accepts an integer or float in `[0, 1]`, excluding Booleans. |
| `weighted_probability` | `0.0` | Chance evaluated per walkable cell other than the start. Accepts the same types and range as `wall_probability`. |
| `max_cost` | `9` | Inclusive upper bound for a sampled weight. Requires an integer of at least 2, excluding Booleans, even when weighting is disabled. |
| `seed` | `None` | An integer, including zero or a negative integer, or `None`. Booleans are excluded. `None` requests the random generator's default seeding behavior. |

## Imports and Dependencies

- `Random` from the standard-library `random` module is a pseudorandom number
  generator class. A fresh instance supplies the neighbor choices, probability
  draws, and integer costs for one call.
- `Coordinate` describes the positions stored in the traversal stack. The same
  tuples are used as keys in the visited and protected sets. [Coordinates](coordinates.md)
- `Maze` constructs the open grid and supplies the neighbor queries and validated
  mutations. [Maze](maze.md)

## Line-by-Line Code Explanation

### Lines 1–6 · Module docstring and imports

```python
"""Solvable random maze generation."""

from random import Random

from maze.coordinates import Coordinate
from maze.maze import Maze
```

The first string is the module docstring and states the generator's connectivity
guarantee. Each `from ... import ...` statement binds a name directly. The module can
instantiate `Random` and `Maze`, and refer to `Coordinate` in its stack annotation.

### Lines 9–13 · Validate a probability

```python
def _validate_probability(value: float, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be an integer or float")
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")
```

The underscore marks a helper internal to the module. The annotations name the
expected probability and the parameter name to display if validation fails.
`isinstance(value, (int, float))` accepts instances of either listed numeric type.
The first part of the `or` explicitly rejects `bool`, because a Boolean also passes
an integer type check. An invalid type raises `TypeError` before any comparison.

The chained comparison then requires the inclusive interval from zero to one.
The surrounding `not` makes a failed comparison raise `ValueError`. Infinities
fall outside the interval, and comparisons with `float("nan")` also fail this
test. The `f` strings include the supplied parameter name so the same function can
give useful errors for both probabilities. Success falls through without
changing the value.

### Lines 16–30 · Declare the generator and its keyword options

```python
def generate_maze(
    rows: int,
    cols: int,
    *,
    wall_probability: float = 0.3,
    weighted_probability: float = 0.0,
    max_cost: int = 9,
    seed: int | None = None,
) -> Maze:
    """Generate a reproducible, solvable maze with optional weights.

    Each cell outside a protected start-to-goal path has the given probability
    of becoming a wall. The overall wall fraction can therefore be lower.
    Each walkable cell other than the start is eligible for random weighting.
    """
```

The dimensions are required and can be passed by position or by name. The bare `*`
makes all four options that follow keyword-only. A call such as
`generate_maze(3, 4, wall_probability=0.6, seed=7)` therefore names the behavior it
changes. The values after `=` are used when callers omit those options.
`int | None` describes a seed that may be an integer or `None`, and `-> Maze`
describes the returned object. The docstring names the two different eligible
sets for wall and weight placement.

### Lines 31–39 · Construct the open maze and validate the options

```python
maze = Maze(rows, cols)
_validate_probability(wall_probability, "wall_probability")
_validate_probability(weighted_probability, "weighted_probability")
if isinstance(max_cost, bool) or not isinstance(max_cost, int):
    raise TypeError("max_cost must be an integer")
if max_cost < 2:
    raise ValueError("max_cost must be at least 2")
if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
    raise TypeError("seed must be an integer or None")
```

Line 31 constructs the maze, which validates the dimensions and fills the grid
with walkable unit-cost cells. This happens before the option checks. Lines 32–33
validate the wall probability first and the weighted probability second. Lines
34–37 check the maximum's type and lower bound. A lower bound of 2 keeps the later
weight interval `[2, max_cost]` valid. The check runs even for `weighted_probability=0`.

Line 38 uses `is not None` to recognize an explicit seed. `and` short-circuits
when the seed is `None`. For a supplied seed, the parenthesized tests accept only a
non-Boolean integer and line 39 raises `TypeError` otherwise. The generator reaches
its random phase only after these validations succeed.

### Lines 41–43 · Initialize the random stream and the search state

```python
rng = Random(seed)
stack: list[Coordinate] = [maze.start]
visited = {maze.start}
```

Line 41 initializes a local `Random` instance with its own state. An integer seed
sets its starting state so the same sequence of operations and inputs can reproduce
the same draws. `None` uses the class's default seed initialization. The program
uses methods on this instance throughout the call, which leaves Python's module-level
random generator state alone.

Line 42 puts the start coordinate into a list that will act as a last-in, first-out
stack. The variable annotation describes its element type. The set literal on
line 43 records the start as visited. The stack holds the current branch, while the
set remembers all visits, including cells removed from the current branch later.

### Lines 45–50 · Find the current cell's unvisited candidates

```python
while stack[-1] != maze.goal:
    current = stack[-1]
    unvisited = [
        neighbor for neighbor in maze.get_neighbors(current)
        if neighbor not in visited
    ]
```

Index `-1` selects the last list item, the top of the stack. The loop stops when that
coordinate equals the goal. A one-cell maze starts with the goal at the top and
skips the body. Otherwise the current cell is read without popping it. The list
comprehension gathers the legal neighbors from the maze and keeps only those outside
`visited`. `get_neighbors()` supplies up, right, down, left order among the legal
neighbors. The comprehension preserves that order. All cells are walkable during
this phase, so only the boundaries and prior visits filter the candidates.

### Lines 51–56 · Descend to a random neighbor or backtrack

```python
if unvisited:
    neighbor = rng.choice(unvisited)
    visited.add(neighbor)
    stack.append(neighbor)
else:
    stack.pop()
```

A nonempty list is truthy. `rng.choice(unvisited)` selects one of its items uniformly
using the local random stream. The code marks it visited and appends it to the
stack, so the next iteration considers that child before trying siblings. Selecting
from a freshly built candidate list gives the traversal its randomized order.

An empty candidate list means the branch has run out of unvisited neighbors.
`stack.pop()` removes the last cell and exposes its predecessor. On the next pass
the comprehension builds that predecessor's candidate list again. A popped cell
stays in `visited`, so future candidate lists exclude it. This iterative depth-first
traversal is the generator's route-building procedure.

### Lines 58–63 · Protect the final branch and place walls

```python
protected = set(stack)
for row in range(rows):
    for col in range(cols):
        position = (row, col)
        if position not in protected and rng.random() < wall_probability:
            maze.set_wall(position)
```

Line 58 converts the successful stack into a set for fast membership checks.
Every cell of the surviving branch belongs to `protected`, including the start and
goal. Cells that were visited and popped can still become walls.

The nested loops visit every position in row-major order. `range(rows)` and
`range(cols)` yield the valid zero-based indices, and line 61 forms a coordinate
pair. If the coordinate is protected, `and` short-circuits before calling
`rng.random()`. An unprotected coordinate gets a draw in `[0.0, 1.0)` and becomes
a wall only if the draw is strictly below `wall_probability`. `maze.set_wall(position)`
uses the default Boolean argument `True`. Even a wall probability of zero executes
the draws for unprotected positions, and all comparisons then fail.

The final wall count is the number of eligible draws below the threshold. At
probability 1 every unprotected position becomes a wall, while the protected cells
remain open.

### Lines 65–72 · Sample weights for eligible walkable cells

```python
if weighted_probability > 0.0:
    for row in range(rows):
        for col in range(cols):
            position = (row, col)
            if position == maze.start or maze.get_cell(position).is_wall:
                continue
            if rng.random() < weighted_probability:
                maze.set_cost(position, rng.randint(2, max_cost))
```

Line 65 skips the whole weighting pass for zero probability. When the pass runs,
the nested loops again enumerate positions row by row. Line 69 excludes the start
and every wall. `or` short-circuits, so the starting cell skips the wall lookup as
well. `continue` advances to the next column without a weight draw for that position.

Line 71 tests a fresh probability draw for each remaining walkable cell. A
successful draw triggers `rng.randint(2, max_cost)`, which can produce either
endpoint of that integer interval and any integer between them. `set_cost()`
applies the sampled number while preserving walkability. Unselected cells,
walls, and the start keep the constructor's cost of 1. Protected-route cells are
eligible in this pass. In particular, a distinct goal can receive a weight and a
later search pays that cost on the move into it.

### Line 74 · Return the configured model

```python
return maze
```

The function returns the same maze instance constructed on line 31, now with its
sampled walls and costs. The stack, visited set, protected set, and RNG are local
to the call. Callers can use the returned maze just like one they configured
manually.

## Practical Examples

### Trace a protected route with backtracking

The verified trace below uses a two-row, four-column grid and `seed=6`. The route
phase begins with every cell open, stack `[S]`, and visited set `{S}`. For the
completed maze, set both probabilities to 1 and `max_cost=2`.

```text
S A B C
D E F G
```

| Current | Unvisited neighbors in list order | Action | Stack afterward |
| --- | --- | --- | --- |
| `S` | `[A, D]` | Choose and mark `A`. | `[S, A]` |
| `A` | `[B, E]` | Choose and mark `E`. | `[S, A, E]` |
| `E` | `[F, D]` | Choose and mark `D`. | `[S, A, E, D]` |
| `D` | `[]` | Pop `D`. Its only neighbors, `S` and `E`, are visited. | `[S, A, E]` |
| `E` | `[F]` | Choose and mark `F`. `D` is still visited. | `[S, A, E, F]` |
| `F` | `[B, G]` | Choose and mark `B`. | `[S, A, E, F, B]` |
| `B` | `[C]` | Choose and mark `C`. | `[S, A, E, F, B, C]` |
| `C` | `[G]` | Choose and mark `G`. The next loop check stops. | `[S, A, E, F, B, C, G]` |

Only `D` is outside the final stack, so only `D` becomes a wall. Every other cell
except `S` costs 2. The protected path takes six moves and costs 12. The same open
cells also allow `S → A → B → C → G`, with four moves costing 8. Keeping a
route open guarantees reachability, and this example shows why the protected route
need not be a shortest or cheapest one.

```python
from maze.generation import generate_maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost

maze = generate_maze(
    2, 4, wall_probability=1.0, weighted_probability=1.0, max_cost=2, seed=6
)
protected_route = ((0, 0), (0, 1), (1, 1), (1, 2), (0, 2), (0, 3), (1, 3))
assert maze.get_cell((1, 0)).is_wall
assert calculate_path_cost(maze, protected_route) == 12

result = BreadthFirstSearch().search(maze)
assert result.path == ((0, 0), (0, 1), (0, 2), (0, 3), (1, 3))
assert result.statistics.path_cost == 8
```

### Generate a maze with default costs

```python
from maze.generation import generate_maze
from maze.search.bfs import BreadthFirstSearch

maze = generate_maze(3, 4, seed=42)
assert all(cell.cost == 1 for row in maze.grid for cell in row)
assert BreadthFirstSearch().search(maze).found
```

The default `weighted_probability=0.0` leaves costs at 1. Wall placement still
uses the default probability of 0.3 for the cells it can sample.

### Give every eligible cell a weight

```python
from maze.generation import generate_maze

maze = generate_maze(
    1, 4, wall_probability=1.0, weighted_probability=1.0, max_cost=2, seed=42
)
assert [cell.cost for cell in maze.grid[0]] == [1, 2, 2, 2]
assert all(not cell.is_wall for cell in maze.grid[0])
assert maze.get_movement_cost((0, 2), maze.goal) == 2
```

The single row makes every cell part of the protected route. All the non-start
cells, including the goal, receive the only possible sampled weight.

### Reproduce a weighted maze and compare seeds

```python
import random

from maze.generation import generate_maze

before = random.getstate()
options = {"wall_probability": 0.6, "weighted_probability": 0.7}
first = generate_maze(4, 5, seed=7, **options)
other = generate_maze(4, 5, seed=8, **options)
second = generate_maze(4, 5, seed=7, **options)

assert first.to_json() == second.to_json()
assert first.grid is not second.grid
assert first.to_json() != other.to_json()
assert random.getstate() == before
```

The two seed-7 calls return equal maze data in separate grids, even with another
call between them. Here seed 8 produces a different maze. Different seeds can also
produce equal results, for example on a one-cell grid. The final assertion checks
that none of these calls advanced the module-level random stream.

### Generate a rectangular maze

```python
from maze.generation import generate_maze
from maze.search.bfs import BreadthFirstSearch

maze = generate_maze(2, 5, wall_probability=0.8, seed=12)
assert (maze.rows, maze.cols) == (2, 5)
assert (maze.start, maze.goal) == ((0, 0), (1, 4))
assert BreadthFirstSearch().search(maze).found
```

Coordinates reflect the distinct height and width. Even with a high wall
probability, a legal route connects the opposite corners.

### Generate a single-cell maze

```python
from maze.cell import Cell
from maze.generation import generate_maze
from maze.search.bfs import BreadthFirstSearch

maze = generate_maze(1, 1, wall_probability=1.0, weighted_probability=1.0, seed=42)
assert (maze.start, maze.goal) == ((0, 0), (0, 0))
assert maze.get_cell((0, 0)) == Cell()
result = BreadthFirstSearch().search(maze)
assert result.path == ((0, 0),)
assert result.statistics.path_length == result.statistics.path_cost == 0
```

The route phase needs no moves. The sole cell is protected from walls and skipped
during weighting because it is also the start.

## Edge Cases

| Case | Behavior |
| --- | --- |
| One cell | The initial stack already reaches the goal. The result has a single walkable unit-cost cell. |
| A single row or column | The only simple start-to-goal path passes through every cell. Every cell is protected from walls. Interior and goal cells are still eligible for weights. |
| Rectangular maze | Each axis uses its own bound. The goal is `(rows - 1, cols - 1)`. |
| `wall_probability=0` or `wall_probability=1` | Zero leaves all cells open. One walls every unprotected cell. |
| `weighted_probability=0` or `weighted_probability=1` | Zero skips the weighting scan. One weights every walkable cell other than the start. |
| `max_cost=2` | Every selected weighted cell gets cost 2. |
| Noninteger, Boolean, zero, or negative dimensions | `Maze` rejects the type with `TypeError` or a nonpositive integer with `ValueError`. |
| Invalid probability | Booleans and values outside the numeric types raise `TypeError`. Values outside `[0, 1]`, including infinities and NaN, raise `ValueError`. |
| Invalid maximum cost | `TypeError` for a Boolean or other non-integer. `ValueError` for an integer below 2, including with weighting disabled. |
| Invalid seed type | `TypeError` for a value outside `None` and non-Boolean integers, such as `True`, `"42"`, or `1.5`. |
| Repeated valid integer seed | Equal dimensions and options reproduce cell values on the same implementation and runtime. Each call creates its own maze and random stream. |

The tests cover validation, probability boundaries, seeded state isolation, and
solvability with all five search strategies. [Generator tests](../../tests/test_generation.py) ·
[Generation integration tests](../../tests/test_generation_integration.py)

## Design Decisions

### Why the protected branch guarantees solvability

Before wall placement, the positive-sized rectangular grid is connected through
cardinal moves. Each push adds a legal neighbor to the previous stack top. The
visited set prevents cycles in that branch and bounds each coordinate to one push.
Each coordinate can also be popped at most once. If the stack were to empty
without reaching the goal, every reachable cell would have been exhausted, since
a frame is popped only after all its neighbors have been visited. The goal is
reachable in the open grid, so it must become the stack top before exhaustion.

At that point the stack is a sequence of adjacent walkable coordinates from start
to goal. The wall pass tests membership in its set, so it keeps the entire sequence
open. The weight pass updates only costs. This preserves the sequence as a legal
route regardless of how many extra walls are placed or how much entering its cells
costs.

### Why use one local random stream

The private generator makes maze generation independent of random draws made
elsewhere. A caller can supply a seed and reproduce a fixture for a test or lesson.
The draws are consumed in a fixed sequence for the protected traversal and the
row-major wall pass, followed by any weight draws. Holding the dimensions, seed,
and wall probability fixed gives the same wall layout when only the weighting
settings change, because those settings affect draws after the wall pass.

### Why sample eligible positions individually

The protected set provides a direct membership check at each position. With `P`
protected cells out of `N`, at most `N - P` can become walls. The actual count
depends on how many eligible draws pass the threshold, so the configured
probability is a per-cell setting and the overall wall fraction is an outcome.
Using a separate cost pass with the model's `set_cost()` preserves the resulting
wall layout. Finding an optimal route on that weighted layout is a later job for
the search algorithms. [Uniform-Cost Search](../ucs.md) · [A*](../astar.md)

## Complexity Analysis

Let `N = rows × cols` be the number of grid cells, `V` the number of distinct
coordinates visited while building the route, and `P` the final number of protected
cells. Then `P ≤ V ≤ N`. The bounds below assume expected constant-time set
membership, bounded-size coordinate and cost integers, and expected constant
work per random draw or bounded selection.

| Phase | Time | Storage |
| --- | --- | --- |
| Initialize `Maze` | `Θ(N)` | `Θ(N)` for the grid. |
| Build the protected route | `O(V)` | `O(V)` for the stack and visited set. Each iteration adds or pops a cell, and its neighbor list holds at most four entries. |
| Make the protected set | `O(P)` | `O(P)` additional space containing the final branch's coordinates. |
| Place walls | `Θ(N)` | A constant amount of loop state. The pass makes `N - P` wall draws and replaces up to that many cells. |
| Assign weights | `Θ(N)` when enabled and `O(1)` when disabled | A constant amount of loop state. The pass makes one probability draw per eligible cell and one additional integer draw per accepted weight. |

Successful generation therefore takes expected `Θ(N)` time, including grid
initialization and the full wall scan. Total space including the returned maze is
`Θ(N)`. Temporary traversal storage is bounded by `O(V)` beyond the grid, even
though the method can recompute a cell's small neighbor list after backtracking.

## Key Takeaways

The generator first uses randomized DFS on the open grid to secure a route. It then
samples walls outside that route and optionally weights the remaining walkable cells
other than the start. The local seeded random stream makes a valid configuration
reproducible while keeping the generator independent of unrelated random draws.
