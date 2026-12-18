# Search Execution Timing

Follow the walkthrough alongside [maze/search/timing.py](../../maze/search/timing.py).

## Overview

`measure_search_execution()` runs an algorithm once with a supplied maze and
returns a pair containing its result and elapsed seconds. It works with any
implementation of the shared `search()` method. The GUI uses it when the user
runs a search, then keeps the result and duration for playback and the final
summary. The duration is associated with that run through the returned pair.
[Search interface](interface.md) · [Search result](result.md)

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `time` | Provides `time.perf_counter()`, a monotonic, high-resolution clock for measuring durations in seconds. |
| `Maze` | Annotates the model passed to the algorithm. [Maze](../core/maze.md) |
| `SearchAlgorithm` | Annotates the object expected to expose the `search(maze)` method. [Search interface](interface.md) |
| `SearchResult` | Annotates the first item of the returned pair. [Search result](result.md) |

## Line-by-Line Explanation

### Lines 1–7 · Module docstring and timing dependencies

```python
"""Measure maze search execution time."""

import time

from maze.maze import Maze
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
```

The first string documents the module's purpose. `import time` binds the
module so the wrapper can call `time.perf_counter()`. The other imports bind
the input, interface, and output types used in the function annotations.

### Lines 10–14 · Declare the wrapper's inputs and output pair

```python
def measure_search_execution(
    algorithm: SearchAlgorithm,
    maze: Maze,
) -> tuple[SearchResult, float]:
    """Run one search and return its result with elapsed seconds."""
```

The function requires an algorithm instance and a maze. The `SearchAlgorithm`
annotation specifies the expected method and its types without adding a
runtime check. The return type `tuple[SearchResult, float]` describes a
two-item tuple. The first item is the algorithm's result and the second is a
floating-point duration in seconds.

### Line 15 · Take the first clock reading

```python
start = time.perf_counter()
```

The call records the clock value in `start` just before the search. The
performance counter is monotonic, so changes to the system's calendar clock
do not move it backward. Its reference point is arbitrary. Subtracting two
readings measures elapsed wall time, including time that passes while the
process is waiting or scheduled off the CPU.

### Line 16 · Run the concrete search once

```python
result = algorithm.search(maze)
```

Python looks up the supplied object's `search` method and calls it with the
same maze instance. The method runs to completion before the next reading
and its returned value is bound to `result`. For the built-in algorithms,
the timed call includes endpoint validation, exploration, event collection,
and result construction. On success it also includes path reconstruction
and path cost calculation.
[Endpoint validation](validation.md) · [Path reconstruction](path.md) ·
[Path cost](cost.md)

An unsuccessful search that returns `SearchResult(found=False)` is measured
normally. If an algorithm raises, the same exception exits the wrapper at
the call, before the second reading.

### Lines 17–18 · Subtract the readings and return the result

```python
elapsed = time.perf_counter() - start
return result, elapsed
```

The second reading is taken after the method returns. Subtracting `start`
gives the elapsed time as a float in seconds. The function returns that value
as computed, with no rounding or conversion to milliseconds.

The comma in `return result, elapsed` packs a tuple. A caller can unpack it
as `result, elapsed = measure_search_execution(algorithm, maze)`. The first
item is the exact object the algorithm returned. Its statistics and events
stay in the result, and the duration is stored in the second tuple item.

## Practical Examples

### Time a real breadth-first search

```python
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.timing import measure_search_execution

maze = Maze(2, 2)
result, elapsed = measure_search_execution(BreadthFirstSearch(), maze)

assert result.found
assert result.path == ((0, 0), (0, 1), (1, 1))
assert isinstance(elapsed, float) and elapsed >= 0.0
print(f"Execution time: {elapsed:.6f} s")
```

BFS returns the two-move route through the upper-right cell. The printed
duration is shown to six decimal places, as in the GUI. The raw `elapsed`
value remains in seconds with the precision of the subtraction. The number
can vary with system load, process scheduling, and interpreter state even
on the same maze.

### Verify the subtraction with controlled readings

```python
from unittest.mock import patch

from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.timing import measure_search_execution

with patch("maze.search.timing.time.perf_counter", side_effect=(100.0, 100.125)):
    result, elapsed = measure_search_execution(BreadthFirstSearch(), Maze(1, 1))

assert result.found and result.path == ((0, 0),)
assert elapsed == 0.125
```

The BFS call still runs. Only the two readings are supplied by the example,
so the observed duration is exactly `100.125 - 100.0`.

## Edge Cases

- Identical clock readings produce `0.0` seconds. A very small positive
  value can also display as `0.000000 s` after formatting.
- The return of a normal failure result still leads to the second reading
  and produces a result-duration pair.
- An exception from the search prevents the second reading and the return
  of a pair. The wrapper does not catch or retry the original search.
- The wrapper relies on the calling convention and forwards the maze to
  the chosen algorithm. For example, an object missing the `search`
  attribute raises `AttributeError` during the call.
  [Timing tests](../../tests/test_search_timing.py)

## Design Decisions

The duration measures the work between the two clock reads. In the GUI, maze
generation and algorithm instantiation happen before those reads. Playback
is scheduled only after the wrapper returns, so the same run has three
distinct quantities.

| Quantity | What contributes |
| --- | --- |
| Search execution time | The synchronous `search(maze)` call, including creation of the result and its event records. |
| Search animation duration | Playback of the completed event log. It depends on the event count, selected delays, and pauses or stepping. |
| GUI rendering time | Drawing cells and the exploration or solution overlays. This includes the renderer's own validation and drawing work outside the timed search. |

The window stores the elapsed value with the completed result. After playback,
the formatter displays it using `elapsed:.6f` followed by `s`. Changes to
animation speed alter playback delays while the stored measurement refers to
the search that already ran. [Window search call](../../maze/gui/window.py#L274-L298) ·
[Playback scheduling and completion](../../maze/gui/window.py#L174-L204) ·
[Result formatting](../../maze/gui/window.py#L61-L73)

The wrapper adds constant overhead to the algorithm's own time and space
requirements. It makes two clock reads on normal return and packages the
existing result with one additional value.

## Key Takeaways

Two performance-counter readings surround one synchronous search call.
Their difference measures elapsed seconds for that call. The completed result
and duration travel together to the GUI, which plays the recorded events afterward.
