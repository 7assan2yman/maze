# Parent-Based Path Reconstruction

Follow the walkthrough alongside [maze/search/path.py](../../maze/search/path.py).

## Overview

The search algorithms record a predecessor for each reached coordinate. After
they find the goal, `reconstruct_path()` follows those parent links back to the
start and returns the coordinates ordered from start to goal. BFS, DFS, UCS,
and the shared engine for Greedy Best-First and A* all use this helper.

The helper works with the recorded links. The algorithms then price the resulting
path against the maze and place the ordered tuple in the result.
[Path cost](cost.md) · [Search result](result.md) · [Shared Best-First engine](../best_first.md)

## Imports and Dependencies

The module imports `Coordinate` from `maze.coordinates`. The alias describes
two-integer `(row, column)` tuples. Their values can be dictionary keys and set
members, which lets this code look up predecessors and detect repeated coordinates.
The module receives no maze instance. [Coordinates](../core/coordinates.md)

## Line-by-Line Explanation

### Lines 1–3 · Module docstring and coordinate import

```python
"""Reconstruct paths from search parent mappings."""

from maze.coordinates import Coordinate
```

The first string documents the module's purpose. The import binds the
`Coordinate` alias directly for the type annotations used below.

### Lines 6–13 · Validate one coordinate value

```python
def _validate_coordinate(position: object, name: str) -> None:
    if not isinstance(position, tuple) or len(position) != 2:
        raise TypeError(f"{name} must be a tuple of two integers")
    if any(
        isinstance(index, bool) or not isinstance(index, int)
        for index in position
    ):
        raise TypeError(f"{name} must be a tuple of two integers")
```

The leading underscore marks this as an internal helper. The `object` annotation
allows the check to receive an arbitrary value for `position`. `name` identifies
whether it is checking the start, goal, or a parent, and its value appears in
the error message. On success the function falls through and returns `None`.

The first condition requires a tuple of exactly two items. `or` short-circuits
so `len()` is only called after the tuple check passes. The generator expression
in `any()` tests each coordinate component. A Boolean is explicitly rejected
because `bool` is a subclass of `int`. Other non-integers also cause `TypeError`.
`any()` stops as soon as a component fails. The check establishes the coordinate
format, and a maze lookup would be needed to establish bounds or walkability.

### Lines 16–21 · Declare the parent map and ordered path

```python
def reconstruct_path(
    parents: dict[Coordinate, Coordinate | None],
    start: Coordinate,
    goal: Coordinate,
) -> tuple[Coordinate, ...]:
    """Follow parent references from goal to start and return the ordered path."""
```

The dictionary maps each reached coordinate to the coordinate from which the
recorded route entered it. `Coordinate | None` allows the special value `None`
at the root, where the start has no predecessor. The arguments name the start
and goal explicitly. The return annotation describes a tuple of coordinates
of any length, which can also represent an absent route as an empty tuple.

### Lines 22–29 · Validate the inputs and test whether the goal is recorded

```python
if not isinstance(parents, dict):
    raise TypeError("parents must be a dictionary")
_validate_coordinate(start, "start")
_validate_coordinate(goal, "goal")
if start not in parents or parents[start] is not None:
    raise ValueError("start must be present with no parent")
if goal not in parents:
    return ()
```

The implementation requires a dictionary at runtime. It checks both endpoint
values before membership or indexing, so malformed arguments get a coordinate
`TypeError`. It then requires a start entry with value `None`. The `or` guard
skips `parents[start]` when the key is absent, so either invalid root state
raises the declared `ValueError`.

Only after those checks does the function look for the goal. When the key is
absent it returns `()` immediately. This signals that the map contains no
recorded route to the goal. A map produced by a search still in progress could
also lack a goal entry. Reachability is up to the search that built the map.

### Lines 31–38 · Walk backward and detect cycles

```python
path: list[Coordinate] = []
visited: set[Coordinate] = set()
current = goal
while current != start:
    if current in visited:
        raise ValueError("parent chain contains a cycle")
    visited.add(current)
    path.append(current)
```

The path list collects coordinates in goal-to-start order. `set()` creates an
empty `visited` set for this reconstruction. It tracks positions independently
of any visited state used by the search. Starting from the goal, the loop runs until
it reaches the start. If the current coordinate is already in the set, the
parent links have led back to an earlier position and a `ValueError` stops the
cycle. Otherwise the code records the position in both containers.

### Lines 40–46 · Follow one parent link safely

```python
if current not in parents:
    raise ValueError("parent chain contains a missing coordinate")
parent = parents[current]
if parent is None:
    raise ValueError("parent chain ends before reaching start")
_validate_coordinate(parent, "parent")
current = parent
```

These lines run inside the loop. The membership check catches a link that led
to a coordinate with no parent entry and raises `ValueError` before dictionary
indexing could raise `KeyError`. A `None` parent also raises `ValueError` here
because the current coordinate is still different from the start.

The coordinate validator checks the non-`None` predecessor before the next
iteration uses it in set or dictionary lookups. Assigning `current = parent`
then advances one link toward the start. The function visits only the entries
needed for this goal's chain.

### Lines 48–50 · Include the start and reverse the path

```python
path.append(start)
path.reverse()
return tuple(path)
```

The loop stops at the start before appending it, so line 48 adds it explicitly.
`list.reverse()` changes the local list in place to start-to-goal order.
`tuple(path)` creates an immutable sequence that a `SearchResult` can store
directly. When the start equals the goal, the loop is skipped, and these lines
return the one-element tuple `(start,)` after the root check succeeds.

## Practical Examples

### Follow a complete chain

```python
from maze.search.path import reconstruct_path

parents = {
    (0, 0): None,
    (0, 1): (0, 0),
    (1, 1): (0, 1),
}

path = reconstruct_path(parents, (0, 0), (1, 1))
assert path == ((0, 0), (0, 1), (1, 1))
assert parents[(0, 0)] is None
```

| Current position | Action | Collected list |
| --- | --- | --- |
| `(1, 1)` | Append the goal, then look up parent `(0, 1)`. | `[(1, 1)]` |
| `(0, 1)` | Append the coordinate, then look up parent `(0, 0)`. | `[(1, 1), (0, 1)]` |
| `(0, 0)` | Exit the loop and append the start. | `[(1, 1), (0, 1), (0, 0)]` |

Reversing the list gives the asserted tuple. The dictionary still maps each
coordinate to its original predecessor.

### Distinguish an absent goal from a zero-move path

```python
from maze.search.path import reconstruct_path

start = (0, 0)
parents = {start: None}
assert reconstruct_path(parents, start, (0, 1)) == ()
assert reconstruct_path(parents, start, start) == ((0, 0),)
```

The first map has no entry for the requested goal. The second lookup has
already reached the goal at the start.

### Detect a cycle

```python
from maze.search.path import reconstruct_path

parents = {(0, 0): None, (0, 1): (1, 1), (1, 1): (0, 1)}
try:
    reconstruct_path(parents, (0, 0), (1, 1))
except ValueError as error:
    print(error)
```

The links return to `(1, 1)` before reaching the root. The example prints
`parent chain contains a cycle`.

## Edge Cases

| Parent data or arguments | Behavior |
| --- | --- |
| Non-dictionary `parents` or a malformed start, goal, or followed parent coordinate | Raises `TypeError`. |
| Start missing or mapped to a non-`None` value | Raises `ValueError` before checking whether the goal is present. |
| Goal missing with a valid root | Returns `()`. |
| Present goal leads to a missing intermediate coordinate | Raises `ValueError` for the incomplete chain. |
| Chain reaches `None` at a coordinate other than the start | Raises `ValueError` for an early end. |
| Link points to itself or closes a longer cycle | Raises `ValueError` when a coordinate repeats. |
| Extra entries unrelated to the chosen chain | Leaves those entries untouched and unread. |
| A well-formed chain of distant or out-of-bounds coordinate pairs | Follows the chain. The helper checks links and coordinate types. Path legality is checked against a maze elsewhere. |

The tests cover these distinctions and reconstruct a long chain iteratively.
[Path tests](../../tests/test_search_path.py)

## Design Decisions

Storing a predecessor per reached cell shares common path prefixes implicitly.
For example, two frontier cells with the same parent share all the links from
that parent back to the start. Copying a full prefix into each frontier entry
would repeat that storage and require a copy when extending a route. With
parent pointers, a search can record or replace just one parent when it accepts
a route and build the full path only at success.

The built-in searches call reconstruction once they select the goal. An empty
tuple there would violate their expectation of a recorded goal and triggers an
internal `RuntimeError` in the algorithm. Frontier exhaustion follows the
failure branch directly and returns an empty result path. The reconstructed
success path then goes to the cost helper to verify legal moves and total
their prices. [BFS](../bfs.md) · [DFS](../dfs.md) · [UCS](../ucs.md) ·
[Shared Best-First engine](../best_first.md) · [Path cost](cost.md)

### Complexity

Let `k` be the number of coordinates on a successfully reconstructed path,
including the endpoints. With expected constant-time dictionary and set
operations, reconstruction takes `Θ(k)` time and `Θ(k)` additional space. It
visits each chain link once, then reverses the list and copies its references
into a tuple. It also keeps a local set for cycle detection. These bounds depend
on the chain length. A missing goal returns after a fixed number of checks,
even when the parent map contains many other entries.

## Key Takeaways

The start's `None` parent marks a valid root. An absent goal gives an empty
tuple. A recorded goal needs a complete, acyclic chain to that root, and the
helper reverses the recovered coordinates for the caller.
