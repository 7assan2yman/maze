# Maze

Maze is a Python-based Artificial Intelligence course project intended to demonstrate search algorithms through an interactive maze-solving application. The interactive features are planned; the current application only prints an initialization message.

## Overview

The project aims to:

- Represent mazes as searchable environments.
- Implement informed and uninformed search algorithms.
- Visualize how algorithms explore possible paths.
- Compare the performance of different search strategies.
- Support interactive maze solving.

## Project Status

Maze is in early development. Currently available:

- An importable `maze` package with `search` and `gui` subpackages, which do not yet contain implementations.
- Two application entry points that share the same `main()` function.
- A standard-library `unittest` smoke test for the application entry point.

## Planned Features

The following functionality is planned and is not yet implemented:

- Maze creation and editing.
- Weighted cells and obstacles.
- Breadth-First Search (BFS).
- Depth-First Search (DFS).
- Uniform-Cost Search (UCS).
- Greedy Best-First Search.
- A* Search.
- Tkinter graphical interface.
- Step-by-step search visualization.
- Algorithm performance comparison.
- Human gameplay.
- Random maze generation.

## Requirements

- Python 3.11 or newer.
- No third-party runtime dependencies at this stage.

## Getting Started

From the parent directory of an existing checkout named `maze`, enter the repository:

```bash
cd maze
```

Run either application entry point from the repository root:

```bash
python -m maze
```

```bash
python main.py
```

Both commands currently print:

```text
Maze AI project initialized.
```

They do not start a game yet.

## Running Tests

Run the smoke test with explicit discovery:

```bash
python -m unittest discover -s tests -v
```

Default discovery also works from the repository root:

```bash
python -m unittest
```

The current test checks the output of the application entry point.

## Development Commands

If Make is available, these optional shortcuts run the same commands:

```bash
make run
```

Runs the application.

```bash
make test
```

Runs the automated tests. To use a different Python interpreter:

```bash
make test PYTHON=/path/to/python
```

The direct Python commands above also work without Make.

## Project Structure

```text
maze/
├── .gitignore
├── README.md
├── Makefile
├── main.py
├── pyproject.toml
├── maze/
│   ├── __init__.py
│   ├── __main__.py
│   ├── app.py
│   ├── search/
│   │   └── __init__.py
│   └── gui/
│       └── __init__.py
├── tests/
│   ├── __init__.py
│   └── test_app.py
└── docs/
    └── .gitkeep
```

- `maze/` contains the application entry point and will hold maze logic and shared utilities.
- `maze/search/` is reserved for search algorithms and heuristics.
- `maze/gui/` is reserved for the Tkinter interface and visualization.
- `tests/` contains automated tests.
- `docs/` is reserved for project documentation.
- `main.py` runs the same application entry point as `python -m maze`.
- `pyproject.toml` defines package metadata and Python requirements.

## Development Roadmap

1. Maze environment and data model.
2. Search infrastructure and algorithms.
3. Graphical interface.
4. Search visualization and animation.
5. Algorithm comparison.
6. Human gameplay and maze generation.
7. Testing, documentation, and final presentation.
