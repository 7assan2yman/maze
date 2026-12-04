# Maze

Maze is a Python AI course project that aims to demonstrate pathfinding and human gameplay on automatically generated mazes. Milestones 1 and 2 are complete: the package and maze data model are implemented. The application entry points currently print an initialization message; the interactive GUI and search algorithms are not yet implemented.

## Current functionality

- An importable Python package and command-line entry points.
- Immutable `Cell` objects with wall status and positive integer movement costs.
- Zero-based `(row, column)` coordinates and ordered up, right, down, left offsets.
- A grid with validated dimensions, coordinates, and boundaries.
- Read-only start and goal positions with atomic, validated relocation through `set_endpoints()`.
- Programmatic wall placement and removal, weighted-cell costs, and endpoint protection.
- Walkable neighbor lookup, four-direction movement, and destination-cell movement costs.
- Grid reset, immutable snapshots and restoration, and JSON serialization and loading.
- Standard-library unit tests and a GitHub Actions test workflow.

## Planned features

- Random maze generation with guaranteed solvability and reproducible random seeds.
- Uniform-cost mazes, where every cell costs 1, and optional weighted mazes with higher costs.
- BFS, DFS, UCS, Greedy Best-First Search, and A*.
- Tkinter visualization with step-by-step algorithm execution.
- Algorithm performance comparison.
- Human-controlled gameplay with keyboard movement and human-versus-AI path cost comparison.

Maze layouts will be generated automatically.

## Coordinates, costs, and the Maze API

Coordinates use `(row, column)`: rows increase downward and columns increase rightward. Both indices start at 0.

Every cell costs 1 by default. Weighted generation may assign a positive integer cost greater than 1. Walls are impassable regardless of their stored cost. Moving into a walkable cell costs that destination cell's cost; the initial accumulated cost at the start is 0. BFS minimizes the number of moves, while UCS minimizes total traversal cost. A* can minimize total cost with an appropriate admissible heuristic.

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
│       └── __init__.py
├── tests/
│   ├── __init__.py
│   ├── test_app.py
│   ├── test_cell.py
│   ├── test_coordinates.py
│   └── test_maze.py
└── docs/
    └── .gitkeep
```

The `maze/gui` and `maze/search` packages are reserved for later milestones.

## Development roadmap

1. **Complete:** project initialization and entry points.
2. **Complete:** maze data model and tests.
3. Search infrastructure and algorithms.
4. Random maze generation before GUI integration.
5. Tkinter GUI and search visualization.
6. Algorithm comparison.
7. Human gameplay.
8. Final testing, documentation, and presentation.
