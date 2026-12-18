# Search Algorithm Interface

Follow the walkthrough alongside [maze/search/interface.py](../../maze/search/interface.py).

## Overview

`SearchAlgorithm` describes a common calling convention. A search implementation
accepts a `Maze` through its `search()` method and returns a `SearchResult`.
BFS, DFS, UCS, Greedy Best-First, and A* each provide that method. Code that
selects or times a search can depend on the method signature and let the
chosen algorithm handle the traversal.

The timing wrapper uses the protocol in its annotation. The GUI maps the
selected name to a concrete class, instantiates it, and passes that object
and the current maze to the wrapper. The finished result can then be read
the same way for any strategy.
[Timing](timing.md) · [Search result](result.md) ·
[Algorithm selection](../../maze/gui/window.py#L21-L27) ·
[Window search call](../../maze/gui/window.py#L274-L298)

```mermaid
sequenceDiagram
    participant App as Application
    participant Timer as Timing wrapper
    participant Search as Concrete search algorithm
    App->>Timer: Algorithm instance and maze
    Timer->>Search: search(maze)
    Note over Search: Validate endpoints, explore, and record events and parents
    Note over Search: On success, reconstruct and price the path
    Search-->>Timer: SearchResult
    Timer-->>App: Result and elapsed seconds
    Note over App: Play events and display the outcome
```

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `typing.Protocol` | Lets the class describe the required method through structural typing. |
| `Maze` | Annotates the input model, which supplies the start, goal, and movement rules. [Maze](../core/maze.md) |
| `SearchResult` | Annotates the output record shared by all the implementations. [Search result](result.md) |

## Line-by-Line Explanation

### Lines 1–6 · Document and import the types of the contract

```python
"""Shared calling convention for maze search algorithms."""

from typing import Protocol

from maze.maze import Maze
from maze.search.result import SearchResult
```

The first string documents the module. Each `from ... import ...` statement
binds a type name. `Protocol` becomes the base of the definition, while
`Maze` and `SearchResult` describe the method's parameter and return value.

### Lines 9–10 · Declare a structural protocol

```python
class SearchAlgorithm(Protocol):
    """Search a maze from its start to its goal."""
```

The class header makes `SearchAlgorithm` a protocol. For static type checking,
a concrete class is compatible when it provides the required method with a
compatible signature. This is structural typing. The shape of the class
supplies the compatibility, so `BreadthFirstSearch` and the other concrete
classes can satisfy the protocol as ordinary classes. The docstring identifies
which endpoints the supplied maze contributes. [BFS implementation](../../maze/search/bfs.py#L15-L24) ·
[UCS implementation](../../maze/search/ucs.py#L16-L21)

### Lines 12–13 · Specify the required search method

```python
def search(self, maze: Maze) -> SearchResult:
    ...
```

`self` is the search object, supplied by Python when the method is called on
an instance. The caller provides the `maze` argument. The parameter annotation
identifies its type and `-> SearchResult` identifies the expected return type.
`...` is the `Ellipsis` expression used here as a placeholder. This definition
supplies the signature for type checking. A real search call runs the concrete
object's method.

Python's annotations describe types for tooling. During execution,
`algorithm.search(maze)` looks up the bound method and calls it. Validation
comes from that implementation, such as its call to the shared endpoint
validator. The protocol has no `@runtime_checkable` decorator, so
`isinstance(obj, SearchAlgorithm)` raises `TypeError`. [Endpoint validation](validation.md)

## Practical Examples

### Call two strategies through one typed function

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.ucs import UniformCostSearch


def solve(algorithm: SearchAlgorithm, maze: Maze) -> SearchResult:
    return algorithm.search(maze)


maze = Maze(2, 3)
maze.set_endpoints((0, 0), (0, 2))
maze.set_cost((0, 1), 9)

bfs = solve(BreadthFirstSearch(), maze)
ucs = solve(UniformCostSearch(), maze)

assert bfs.found and ucs.found
assert bfs.path == ((0, 0), (0, 1), (0, 2))
assert ucs.path == ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2))
assert bfs.statistics is not None and bfs.statistics.path_cost == 10
assert ucs.statistics is not None and ucs.statistics.path_cost == 4
```

Both objects satisfy the same call signature, and both results expose the same
fields. BFS finds the two-move route across the top row. UCS chooses the
four-move detour with a lower total entry cost.
[Breadth-First Search](../bfs.md) · [Uniform-Cost Search](../ucs.md)

## Edge Cases

- `SearchAlgorithm` is a protocol declaration. Attempting to instantiate it
  directly raises `TypeError`. The application creates an instance of a
  concrete search class.
- A caller can still pass an object with no `search` attribute at runtime.
  Trying to evaluate that call raises `AttributeError`. Static checking can
  flag the mismatch earlier when the argument is annotated as `SearchAlgorithm`.
- You can implement the signature with a small test double. The tests use
  ordinary classes that return successful and unsuccessful results to exercise
  the same call without using a particular traversal.
  [Interface tests](../../tests/test_search_interface.py)
- An unsuccessful search still returns a `SearchResult` with `found=False`.
  Invalid inputs may instead raise inside the actual implementation.
  [Search result](result.md) · [Endpoint validation](validation.md)

## Design Decisions

The contract is a single method. It lets one caller run different strategies,
including tests with lightweight replacements, through ordinary method calls.
Each concrete search is responsible for endpoint validation, exploration,
events, reconstruction, and statistics. The caller can time that whole
operation and consume its result through common fields.
[Timing](timing.md) · [Path reconstruction](path.md) · [Search statistics](statistics.md)

The protocol defines the call shape. Time and space complexity belong to the
concrete algorithm, which owns the search state.

## Key Takeaways

A compatible `search(maze) -> SearchResult` method satisfies the protocol.
Applications and the timer use that common method, while the selected
implementation determines how the maze is searched.
