# Maze

Maze is a Python AI course project for studying maze pathfinding. Milestones 1–4 are complete: the project has a validated maze model with walls and weighted cells, five search algorithms, shared results and exploration events, search statistics, execution timing, and unit and integration tests. The application is still under development; its entry points currently print an initialization message.

## Current functionality

- An importable Python package and command-line entry points.
- Immutable `Cell` objects with wall status and positive integer movement costs.
- Zero-based `(row, column)` coordinates and ordered up, right, down, left movement.
- A grid with validated dimensions, coordinates, and boundaries.
- Read-only start and goal positions with atomic, validated relocation through `set_endpoints()`.
- Programmatic wall placement and removal, weighted-cell costs, and endpoint protection.
- Walkable neighbor lookup, four-direction movement, and destination-cell movement costs.
- Grid reset, immutable snapshots and restoration, and JSON serialization and loading.
- Breadth-First Search (BFS), Depth-First Search (DFS), and Uniform-Cost Search (UCS).
- Greedy Best-First Search and A* Search, both using a shared best-first engine.
- Immutable search results, ordered visualization events, statistics, and a shared search protocol.
- Parent-based path reconstruction, endpoint validation, path cost calculation, and execution timing.
- Standard-library unit and integration tests, plus a GitHub Actions test workflow.

## Planned features

- Solvable random maze generation with reproducible seeds, using default-cost or optionally weighted cells.
- Tkinter GUI with step-by-step search animation.
- Algorithm performance comparison interface.
- Human-controlled gameplay with keyboard movement and human-versus-AI path cost comparison.

Solvable random maze generation is the next planned phase.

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
- `SearchEvent` and `SearchEventType` record `DISCOVERED` when a cell first enters the frontier, `EXPANDED` when a non-goal cell is explored, and `GOAL_FOUND` when the goal is accepted. Algorithms produce these events in exploration order for future visualization; GUI animation is not implemented yet.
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

## Requirements and usage

Python 3.11 or newer is required. There are no third-party runtime dependencies. The search algorithms can currently be used programmatically through Python.

From the repository root, either entry point can be run:

```bash
python3 -m maze
python3 main.py
```

Both currently print `Maze AI project initialized.` They do not start a graphical game.

## Tests

Run the full unittest suite with either command:

```bash
make test
python3 -m unittest discover -s tests -v
```

The suite covers the maze data model, shared search infrastructure, each algorithm, weighted optimality, path validity, visualization events, statistics, and cross-algorithm integration. GitHub Actions runs the same unittest discovery in [`.github/workflows/tests.yml`](.github/workflows/tests.yml) on pushes and pull requests.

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
│   ├── maze.py
│   ├── gui/
│   │   └── __init__.py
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

The `maze/gui` package is reserved for future integration.

## Development roadmap

1. **Complete — Milestone 1:** Project initialization.
2. **Complete — Milestone 2:** Maze data model.
3. **Complete — Milestone 3:** Shared search infrastructure.
4. **Complete — Milestone 4:** Five search algorithms and integration tests.
5. **Planned:** Solvable random maze generation.
6. **Planned:** Tkinter GUI and search visualization.
7. **Planned:** Algorithm comparison.
8. **Planned:** Human gameplay and AI comparison.
9. **Planned:** Final testing, documentation, and presentation.
