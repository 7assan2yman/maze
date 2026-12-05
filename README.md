# Maze

Maze is a Python AI course project for studying maze pathfinding. Milestones 1–6 are complete. Its Tkinter application generates solvable mazes with optional weighted cells, runs BFS, DFS, UCS, Greedy Best-First, and A*, animates search exploration, and displays solution paths and statistics. Pause / Resume and Step Forward controls let you inspect the animation.

## Requirements and usage

Use Python 3.11 or newer with Tkinter support for Python 3. Tkinter is part of Python's standard library, but some operating systems package it separately. Launching the GUI requires an active graphical desktop session. No additional third-party Python runtime dependencies or pip installation are required.

On Void Linux, install Python and its Tkinter package with:

```bash
sudo xbps-install -S python3 python3-tkinter
```

`python3-tkinter` provides the Tkinter GUI module on Void Linux. Check that Python can import it without opening a window:

```bash
python3 -c "import tkinter; print(tkinter.TkVersion)"
```

On other operating systems, install your distribution's Python Tkinter package if the module is missing.

From the project root, launch the graphical application with:

```bash
python3 -m maze
```

Alternatively, use either entry point:

```bash
python3 main.py
make run
```

## Current functionality

- An importable Python package and entry points that launch the Tkinter application.
- Immutable `Cell` objects with wall status and positive integer movement costs.
- Zero-based `(row, column)` coordinates and ordered up, right, down, left movement.
- A grid with validated dimensions, coordinates, and boundaries.
- Read-only start and goal positions with atomic, validated relocation through `set_endpoints()`.
- Programmatic wall placement and removal, weighted-cell costs, and endpoint protection.
- Walkable neighbor lookup, four-direction movement, and destination-cell movement costs.
- Grid reset, immutable snapshots and restoration, and JSON serialization and loading.
- Solvable random generation using a protected route, configurable wall probability, and reproducible seeds.
- Optional random costs on walkable cells, with configurable probability and maximum cost.
- Breadth-First Search (BFS), Depth-First Search (DFS), and Uniform-Cost Search (UCS).
- Greedy Best-First Search and A* Search, both using a shared best-first engine.
- Immutable search results, ordered visualization events, statistics, and a shared search protocol.
- Parent-based path reconstruction, endpoint validation, path cost calculation, and execution timing.
- A Tkinter Canvas interface with maze generation controls, search selection, animated exploration, final-path highlighting, search statistics, Pause / Resume, Step Forward, and scrollbars.
- Standard-library, headless unit and integration tests for the model, generator, search algorithms, and GUI, plus a GitHub Actions test workflow.

## Graphical interface

The application generates and displays a maze when it opens. The Canvas uses 32-pixel cells and horizontal and vertical scrollbars for mazes larger than its visible viewport (at most 800 × 600 pixels).

### Maze generation

| Control | Purpose |
|---|---|
| Rows, Columns | Set the maze dimensions independently. |
| Wall probability | Set the chance that an eligible cell outside the protected route becomes a wall. |
| Weight probability | Set the chance that an eligible walkable non-start cell receives a cost above 1. |
| Maximum cost | Set the inclusive upper bound for randomly assigned weighted costs. |
| Seed (optional) | Enter an integer for reproducible walls and costs, or leave blank for random generation. |

The initial values are 15 rows, 20 columns, wall probability 0.3, weight probability 0.25, maximum cost 9, and a blank seed. **Generate New Maze** uses the current fields and redraws the existing Canvas. The GUI accepts at most 2,500 cells in total; it reports invalid settings without replacing the displayed maze. The probabilities are chances for eligible cells, not exact percentages of the grid.

### Search and visualization

Choose **BFS**, **DFS**, **UCS**, **Greedy Best-First**, or **A*** from the algorithm dropdown, then click **Run Search**. The search uses the maze currently on the Canvas. Changing the selection alone does not run a search, and running another algorithm does not regenerate the maze.

The Canvas shows these colors from `maze/gui/renderer.py`:

| Visual state | Color |
|---|---|
| Walkable cell | White (`#ffffff`) |
| Wall | Dark gray (`#374151`) |
| Weighted cell | Amber (`#fbbf24`) |
| Start | Blue (`#2563eb`) |
| Goal | Green (`#15803d`) |
| Grid boundary | Gray (`#9ca3af`) |
| Discovered cell | Cyan outline (`#0891b2`) |
| Expanded cell | Orange outline (`#ea580c`) |
| Goal found | Green outline (`#16a34a`) |
| Final solution path | Purple outline (`#8b5cf6`) |

Exploration highlights show discovered and expanded cells in recorded event order; a successful search also visualizes the goal-found event. The final solution path appears when animation finishes. Outlines leave the start (`S`), goal (`G`), and weighted-cell costs readable. If start and goal share a cell, it is labeled `S/G`; weighted endpoints show their costs too.

Use **Pause** to stop playback and **Resume** to continue from the next event. While paused, **Step Forward** processes exactly one event per click. The read-only speed dropdown offers **Slow** (150 ms), **Normal** (20 ms), and **Fast** (5 ms) delays between events. Speed affects playback, not search computation.

After playback, the results area shows the algorithm, **Path found** or **No path found** status, path length, path cost, nodes discovered, nodes expanded, and execution time. Path length counts moves; path cost sums the costs of cells entered, excluding the starting cell. On a weighted maze, these values can differ. Execution time measures the algorithm itself and excludes animation delays. An unsuccessful search shows `N/A` for path length and cost.

### Typical workflow

1. Launch the GUI.
2. Set maze dimensions and probabilities, and adjust the maximum cost or seed if needed.
3. Click **Generate New Maze**.
4. Select a search algorithm.
5. Click **Run Search**.
6. Watch the exploration animation.
7. Pause or step through events if desired, then resume playback.
8. Examine the final path and statistics.
9. Select another algorithm and run it on the same maze to inspect its result.

## Coordinates, costs, and the Maze API

Coordinates use `(row, column)`: rows increase downward and columns increase rightward. Both indices start at 0. Neighbors are returned in up, right, down, left order.

Every cell costs 1 by default. `set_cost()` can assign a larger positive integer cost. Walls are impassable regardless of their stored cost. Moving into a walkable cell costs that destination cell's cost; the initial accumulated cost at the start is 0.

```python
from maze.maze import Maze

maze = Maze(5, 5)
maze.set_wall((2, 2))
maze.set_cost((1, 3), 7)
maze.set_endpoints((0, 1), (4, 3))

print(maze.get_neighbors((1, 1)))
assert maze.move((1, 1), (0, 1)) == (1, 2)
assert maze.get_movement_cost((1, 2), (1, 3)) == 7

saved = maze.snapshot()
maze.reset()
maze.restore_snapshot(saved)

json_data = maze.to_json()
restored = Maze.from_json(json_data)
assert restored.snapshot() == saved
```

`set_endpoints(start, goal)` moves both endpoints to valid walkable cells together. The `start` and `goal` properties cannot be assigned directly. Snapshots capture the grid; JSON also includes dimensions and endpoints.

## Random maze generation

`generate_maze()` creates a new `Maze` through the Python API:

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
    ...
```

| Parameter | Purpose |
|---|---|
| `rows` | Required positive integer number of rows. |
| `cols` | Required positive integer number of columns. |
| `wall_probability` | Chance that a cell outside the protected route becomes a wall; default `0.3`, range 0–1. |
| `weighted_probability` | Chance that a walkable non-start cell receives a weight; default `0.0`, range 0–1. |
| `max_cost` | Inclusive upper bound for a weighted cost; default `9`, integer at least 2. |
| `seed` | Optional integer seed, including zero or negative values, for reproducibility; default `None`. |

Probabilities are per eligible cell, not exact quotas. Both accept finite integers or floats from 0 through 1. Invalid types, including booleans, raise `TypeError`; out-of-range numeric values raise `ValueError`.

The generator starts with an open grid and uses randomized iterative DFS to find a start-to-goal path. It protects that path, places walls only outside it, then optionally weights eligible walkable cells. The protected route guarantees reachability without retrying generation or running a solver. It need not be the shortest or cheapest route.

With the default `weighted_probability=0.0`, generation leaves every cell at cost 1:

```python
from maze.generation import generate_maze

maze = generate_maze(
    10,
    15,
    wall_probability=0.3,
    seed=42,
)
```

This generates random walls while keeping start and goal connected. To enable weights:

```python
from maze.generation import generate_maze

maze = generate_maze(
    10,
    15,
    wall_probability=0.3,
    weighted_probability=0.4,
    max_cost=9,
    seed=42,
)
```

Here each cell outside the protected route has a 30% chance of becoming a wall. Each remaining walkable cell other than the start has a 40% chance of receiving a random integer cost from 2 through 9, inclusive. `max_cost` is an upper bound, not a fixed assigned cost.

Unselected cells and walls keep cost 1. The start keeps cost 1; the goal may be weighted when it differs from the start. Protected-route cells can also be weighted without becoming blocked. For another configuration, `generate_maze(20, 20, wall_probability=0.5, weighted_probability=0.3, max_cost=7, seed=123)` uses 50% and 30% chances for those two eligible groups, with weighted costs from 2 through 7.

The same parameters and seed reproduce both walls and, when enabled, weighted-cell costs:

```python
from maze.generation import generate_maze

first = generate_maze(10, 10, seed=42)
second = generate_maze(10, 10, seed=42)

assert first.to_json() == second.to_json()
```

Seeded calls use a local random-number generator and leave Python's global random state unchanged. Different seeds may give different mazes, but uniqueness is not guaranteed. Output across future implementation or Python-version changes is not promised.

Generated mazes work with all five [search algorithms](#search-algorithms). Movement charges the cost of entering the destination cell, with no initial charge for the start. BFS minimizes moves; DFS and Greedy do not guarantee an optimum; UCS and A* minimize total movement cost. For example:

```python
from maze.generation import generate_maze
from maze.search.astar import AStarSearch
from maze.search.ucs import UniformCostSearch

maze = generate_maze(
    10,
    10,
    wall_probability=0.3,
    weighted_probability=0.5,
    max_cost=9,
    seed=42,
)

astar = AStarSearch().search(maze)
ucs = UniformCostSearch().search(maze)

assert astar.found
assert ucs.found
assert astar.statistics.path_cost == ucs.statistics.path_cost

print("A* path:", astar.path)
print("Path length:", astar.statistics.path_length)
print("Path cost:", astar.statistics.path_cost)
```

UCS and A* may return different paths with the same minimum cost. Generation supports square and rectangular dimensions, including even sizes. In a single-cell maze, start equals goal; every cell in a single row or column remains walkable because it lies on the only start-to-goal route.

## Search algorithms

| Algorithm | Strategy | Guarantee |
|---|---|---|
| BFS | FIFO queue | Shortest path by number of moves |
| DFS | Depth-first traversal and backtracking | Finds a path if reachable; not optimal |
| UCS | Lowest accumulated movement cost | Minimum total cost |
| Greedy Best-First | Lowest Manhattan distance | No optimality guarantee |
| A* | Accumulated cost plus Manhattan distance | Minimum total cost |

BFS minimizes the number of moves, which may differ from minimum cost in a weighted maze. UCS and A* find minimum-cost paths under this project's positive integer movement costs. DFS and Greedy return valid paths when the goal is reachable, but neither guarantees the shortest or cheapest one.

Greedy and A* use Manhattan distance from a cell `n` to the goal:

```text
h(n) = |row(n) - row(goal)| + |col(n) - col(goal)|

Greedy: f(n) = h(n)
UCS:    f(n) = g(n)
A*:     f(n) = g(n) + h(n)
```

Here `g(n)` is the movement cost accumulated from the start. Manhattan distance ignores walls and cell weights. With four-direction movement and cell costs of at least 1, it never overestimates the remaining cost and is a consistent heuristic for A*.

`maze/search/best_first.py` contains the shared priority queue, Manhattan calculation, insertion-order tie-breaking, parent tracking, optional cost relaxation, events, statistics, and path reconstruction used by Greedy and A*. Greedy prioritizes `h(n)` and keeps the first discovered route to a cell; A* prioritizes `g(n) + h(n)` and can replace a route when a cheaper one is found. UCS currently has its own priority-queue implementation. Use the public algorithm classes for searches.

### Programmatic search

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.dfs import DepthFirstSearch
from maze.search.ucs import UniformCostSearch
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.astar import AStarSearch

maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)

algorithms = {
    "BFS": BreadthFirstSearch(),
    "DFS": DepthFirstSearch(),
    "UCS": UniformCostSearch(),
    "Greedy": GreedyBestFirstSearch(),
    "A*": AStarSearch(),
}

for name, algorithm in algorithms.items():
    result = algorithm.search(maze)
    stats = result.statistics

    print(
        f"{name}: "
        f"found={result.found}, "
        f"moves={stats.path_length}, "
        f"cost={stats.path_cost}"
    )
```

On this maze, BFS and Greedy choose a two-move route costing 10. UCS and A* choose a four-move route costing 4. DFS follows its depth-first traversal order and reports the actual cost of its selected path.

## Search infrastructure

The five algorithms use the shared Milestone 3 APIs:

- `SearchAlgorithm` defines the common `search(maze: Maze) -> SearchResult` calling convention.
- `SearchResult` is an immutable outcome with `found`, an ordered solution `path`, `statistics`, and an ordered tuple of `events`. An unreachable goal produces an empty path.
- `SearchStatistics` reports `nodes_discovered` (unique cells first reached), `nodes_expanded` (non-goal cells explored), `path_length` (moves), and `path_cost` (sum of destination-cell movement costs). Failed searches have `None` for both path metrics. When start equals goal, both are 0.
- `SearchEvent` and `SearchEventType` record `DISCOVERED` when a cell first enters the frontier, `EXPANDED` when a non-goal cell is explored, and `GOAL_FOUND` when the goal is accepted. The GUI animates these events in their recorded order.
- `validate_search_endpoints()` checks that start and goal are valid walkable cells. `reconstruct_path()` builds the final path from parent coordinates. `calculate_path_cost()` checks legal movements and sums their destination-cell costs.
- `measure_search_execution()` runs one search and returns its result with elapsed seconds separately.

### Search timing

```python
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.timing import measure_search_execution

maze = Maze(10, 10)

result, elapsed = measure_search_execution(
    AStarSearch(),
    maze,
)

print(result.found)
print(result.statistics.path_cost)
print(f"Elapsed: {elapsed:.6f} seconds")
```

The helper returns the original `SearchResult` and elapsed time in seconds. Timing is not stored in `SearchStatistics`.

## Tests

Run the full unittest suite with either command:

```bash
make test
python3 -m unittest discover -s tests -v
```

To run only the generator tests:

```bash
python3 -m unittest tests.test_generation -v
python3 -m unittest tests.test_generation_integration -v
```

The suite covers the maze model and search infrastructure; generator validation, reproducibility, and solvability; all five search algorithms; GUI rendering and controls; animation scheduling, Pause / Resume, and Step Forward; cancellation and regeneration; and complete GUI workflows using fake Tkinter widgets. Automated tests run headlessly without opening a window or requiring a graphical desktop. GitHub Actions runs unittest discovery in [`.github/workflows/tests.yml`](.github/workflows/tests.yml) on pushes and pull requests.

## Project structure

```text
maze/
├── .github/
│   └── workflows/
│       └── tests.yml
├── .gitignore
├── LICENSE
├── README.md
├── Makefile
├── main.py
├── pyproject.toml
├── maze/
│   ├── __init__.py
│   ├── __main__.py
│   ├── app.py
│   ├── cell.py
│   ├── coordinates.py
│   ├── generation.py
│   ├── maze.py
│   ├── gui/
│   │   ├── __init__.py
│   │   ├── renderer.py
│   │   └── window.py
│   └── search/
│       ├── __init__.py
│       ├── astar.py
│       ├── best_first.py
│       ├── bfs.py
│       ├── cost.py
│       ├── dfs.py
│       ├── events.py
│       ├── greedy.py
│       ├── interface.py
│       ├── path.py
│       ├── result.py
│       ├── statistics.py
│       ├── timing.py
│       ├── ucs.py
│       └── validation.py
├── tests/
│   ├── __init__.py
│   ├── test_app.py
│   ├── test_cell.py
│   ├── test_coordinates.py
│   ├── test_generation.py
│   ├── test_generation_integration.py
│   ├── test_gui_renderer.py
│   ├── test_gui_window.py
│   ├── test_maze.py
│   ├── test_search_algorithms_integration.py
│   ├── test_search_astar.py
│   ├── test_search_best_first.py
│   ├── test_search_bfs.py
│   ├── test_search_cost.py
│   ├── test_search_dfs.py
│   ├── test_search_events.py
│   ├── test_search_greedy.py
│   ├── test_search_integration.py
│   ├── test_search_interface.py
│   ├── test_search_path.py
│   ├── test_search_result.py
│   ├── test_search_statistics.py
│   ├── test_search_timing.py
│   ├── test_search_ucs.py
│   └── test_search_validation.py
└── docs/
    └── .gitkeep
```

## Development roadmap

1. **Complete — Milestone 1:** Project initialization.
2. **Complete — Milestone 2:** Maze data model.
3. **Complete — Milestone 3:** Shared search infrastructure.
4. **Complete — Milestone 4:** Search algorithms and integration tests.
5. **Complete — Milestone 5:** Solvable random maze generation.
6. **Complete — Milestone 6:** Tkinter GUI and search visualization.
7. **Skipped — Milestone 7:** Algorithm comparison.
8. **Planned — Milestone 8:** Human gameplay and AI comparison.
9. **Planned — Milestone 9:** Final testing, documentation, and presentation.

Milestone 7 was intentionally skipped: users can already run different algorithms on the same maze and inspect each result individually. Milestone 8, human gameplay, is next.
