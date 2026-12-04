# Maze

Maze is a Python AI course project that aims to demonstrate pathfinding and human gameplay on automatically generated mazes. Milestones 1, 2, and 3 are complete: the package, maze data model, and shared search infrastructure are implemented. The application entry points currently print an initialization message; search algorithms and the interactive GUI are not yet implemented.

## Current functionality

- An importable Python package and command-line entry points.
- Immutable `Cell` objects with wall status and positive integer movement costs.
- Zero-based `(row, column)` coordinates and ordered up, right, down, left offsets.
- A grid with validated dimensions, coordinates, and boundaries.
- Read-only start and goal positions with atomic, validated relocation through `set_endpoints()`.
- Programmatic wall placement and removal, weighted-cell costs, and endpoint protection.
- Walkable neighbor lookup, four-direction movement, and destination-cell movement costs.
- Grid reset, immutable snapshots and restoration, and JSON serialization and loading.
- Immutable search results with optional statistics and ordered visualization events, plus a shared search protocol.
- Parent-based path reconstruction, endpoint validation, weighted path cost calculation, and execution timing.
- Standard-library unit and integration tests, plus a GitHub Actions test workflow.

## Planned features

- BFS, DFS, UCS, Greedy Best-First Search, and A*.
- Solvable random maze generation with reproducible seeds, using default-cost or optionally weighted cells.
- Tkinter GUI with step-by-step search animation.
- Algorithm performance comparison.
- Human-controlled gameplay with keyboard movement and human-versus-AI path cost comparison.

The planned development order is search algorithms, then random maze generation, then GUI integration. Maze layouts will be generated automatically; users will not need to draw walls manually.

## Coordinates, costs, and the Maze API

Coordinates use `(row, column)`: rows increase downward and columns increase rightward. Both indices start at 0.

Every cell costs 1 by default. Weighted generation may assign a positive integer cost greater than 1. Walls are impassable regardless of their stored cost. Moving into a walkable cell costs that destination cell's cost; the initial accumulated cost at the start is 0. When implemented, BFS will minimize the number of moves, UCS will minimize total traversal cost, and A* can minimize total cost with an appropriate admissible heuristic.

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

## Search infrastructure

Milestone 3 provides reusable models and utilities for future search algorithms:

- `SearchResult` is an immutable final outcome with a success flag, ordered solution path, optional `SearchStatistics`, and ordered `SearchEvent` objects.
- `SearchEvent` and `SearchEventType` represent `DISCOVERED`, `EXPANDED`, and `GOAL_FOUND` exploration steps. Future algorithms will produce these events for visualization.
- `SearchAlgorithm` is a Python protocol with the common `search(maze: Maze) -> SearchResult` calling convention.
- `reconstruct_path()` builds an ordered path from parent coordinates.
- `validate_search_endpoints()` checks that the start and goal are valid, walkable cells.
- `calculate_path_cost()` checks legal movements and sums destination-cell costs.
- `SearchStatistics` stores nodes discovered, expansion operations, solution path length, and path cost. Path metrics are `None` without a solution and zero for a trivial solution.
- `measure_search_execution()` uses `time.perf_counter()` to return the original result and elapsed seconds separately.

The parent mapping, exploration counts, and event below are supplied manually; no search algorithm runs in this example.

```python
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints

maze = Maze(2, 2)
parents = {
    (0, 0): None,
    (0, 1): (0, 0),
    (1, 1): (0, 1),
}

validate_search_endpoints(maze)
path = reconstruct_path(parents, maze.start, maze.goal)
statistics = SearchStatistics(
    nodes_discovered=3,
    nodes_expanded=2,
    path_length=len(path) - 1,
    path_cost=calculate_path_cost(maze, path),
)
result = SearchResult(
    found=True,
    path=path,
    statistics=statistics,
    events=(SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),),
)

print(result.path)
print(result.statistics.path_cost)
```

Output:

```text
((0, 0), (0, 1), (1, 1))
2
```

## Requirements and usage

Python 3.11 or newer is required. There are no third-party runtime dependencies.

From the repository root, run either entry point:

```bash
python3 -m maze
python3 main.py
```

Both currently print `Maze AI project initialized.` They do not start a game yet.

## Tests

Run the full unit test suite with either command:

```bash
make test
python3 -m unittest discover -s tests -v
```

GitHub Actions runs the same unittest discovery in [`.github/workflows/tests.yml`](.github/workflows/tests.yml) on pushes and pull requests.

## Project structure

```text
maze/
├── .github/
│   └── workflows/
│       └── tests.yml
├── .gitignore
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
│       ├── cost.py
│       ├── events.py
│       ├── interface.py
│       ├── path.py
│       ├── result.py
│       ├── statistics.py
│       ├── timing.py
│       └── validation.py
├── tests/
│   ├── __init__.py
│   ├── test_app.py
│   ├── test_cell.py
│   ├── test_coordinates.py
│   ├── test_maze.py
│   ├── test_search_cost.py
│   ├── test_search_events.py
│   ├── test_search_integration.py
│   ├── test_search_interface.py
│   ├── test_search_path.py
│   ├── test_search_result.py
│   ├── test_search_statistics.py
│   ├── test_search_timing.py
│   └── test_search_validation.py
└── docs/
    └── .gitkeep
```

The `maze/gui` package is reserved for future integration. The `maze/search` package contains infrastructure, with algorithms planned for Milestone 4.

## Development roadmap

1. **Complete — Milestone 1:** project initialization and entry points.
2. **Complete — Milestone 2:** maze data model and tests.
3. **Complete — Milestone 3:** shared search infrastructure and integration tests.
4. **Not started — Milestone 4:** BFS, DFS, UCS, Greedy Best-First Search, and A*.
5. **Planned:** random maze generation before GUI integration.
6. **Planned:** Tkinter GUI and step-by-step search animation.
7. **Planned:** algorithm comparison.
8. **Planned:** human gameplay and human-versus-AI path comparison.
9. **Planned:** final testing, documentation, and presentation.
