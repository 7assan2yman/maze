# Maze Grid and Public API

Follow the walkthrough alongside [maze/maze.py](../../maze/maze.py).

## Overview

`Maze` owns a rectangular grid of cells, its dimensions, and its current start and goal.
It validates coordinates, controls edits to walls and costs, and answers questions about
legal moves. It also supports an in-memory snapshot of the grid and a JSON representation
of the full model, including endpoints.

The axes and step offsets come from the coordinates module. Each grid entry is a
`Cell` value. The generator creates a `Maze` and configures its walls and costs through the
model's methods. Search algorithms consume the resulting maze by reading its endpoints,
enumerating its neighbors, and looking up movement costs as needed.
[Cell](cell.md) · [Coordinates](coordinates.md) · [Maze generation](generation.md) ·
[Uniform-Cost Search](../ucs.md)

```mermaid
flowchart LR
    Cells["Cell"] --> Maze["Maze"]
    Coordinates["Coordinate and DIRECTIONS"] --> Maze
    Generator["generate_maze()"] -->|creates and configures| Maze
    Maze -->|supplies moves and costs| Search["Search algorithms"]
```

## Imports and Dependencies

| Import | Purpose |
| --- | --- |
| `json` | Encodes maze data as JSON text with `dumps()` and decodes that text with `loads()`. |
| `dataclasses.replace` | Constructs a new cell of the same type, changing selected fields and passing the result through normal cell initialization. |
| `Cell` | Supplies each grid entry. It owns validation of wall flags and costs. [Cell](cell.md) |
| `Coordinate` | Describes the two-integer tuples used for positions and movement offsets. [Coordinates](coordinates.md) |
| `DIRECTIONS` | Supplies the allowed cardinal offsets and their order for neighbor enumeration. [Coordinates](coordinates.md) |

## Line-by-Line Code Explanation

### Lines 1–7 · Load the serialization and grid dependencies

```python
"""Two-dimensional maze grid."""

import json
from dataclasses import replace

from maze.cell import Cell
from maze.coordinates import Coordinate, DIRECTIONS
```

The first string is the module docstring. `import json` binds the module name so its
functions are accessed through `json.dumps` and `json.loads`. The `from ... import ...`
statements bind the other names directly, including both names on line 7. These
bindings make the dependencies available when the class is defined and its methods run.

### Lines 10–14 · Define the snapshot type and the maze class

```python
MazeSnapshot = tuple[tuple[Cell, ...], ...]


class Maze:
    """A grid of initially walkable cells."""
```

`MazeSnapshot` is a type alias for an outer tuple of rows whose rows are tuples of
`Cell` objects. Each `...` means the corresponding tuple can contain any number of
items of the annotated type. The restore method checks the specific dimensions at
runtime. `class Maze:` defines the type that owns the grid and endpoints. The
class docstring describes the open grid created by the constructor.

### Lines 16–21 · Validate dimensions before allocating the grid

```python
def __init__(self, rows: int, cols: int) -> None:
    for name, value in (("rows", rows), ("cols", cols)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if value <= 0:
            raise ValueError(f"{name} must be positive")
```

Python calls `__init__` when code constructs a `Maze`. `self` is the new instance, and
`rows: int` and `cols: int` are annotations. The `-> None` annotation describes an
initializer that sets up state without returning a value.

The loop unpacks each pair into a dimension's name and supplied value, checking rows
first. `isinstance(value, int)` alone would accept Boolean values because `bool` is
a subclass of `int`. The first part of the `or` rejects them explicitly, and the
second part rejects other non-integers. `raise TypeError` signals an invalid type.
After the type check, `<= 0` rejects a dimension that would leave the grid with no
valid corner along that axis. `ValueError` signals an integer outside the allowed
range. The `f` strings insert the relevant dimension name in each exception.

### Lines 23–29 · Allocate cells and set the initial corners

```python
self.rows = rows
self.cols = cols
self.grid: list[list[Cell]] = [
    [Cell() for _ in range(cols)] for _ in range(rows)
]
self._start: Coordinate = (0, 0)
self._goal: Coordinate = (rows - 1, cols - 1)
```

Lines 23–24 store the validated dimensions as instance attributes. The grid's
annotation describes a list of row lists. The outer comprehension evaluates a
fresh inner comprehension once for each row. The inner comprehension constructs a
fresh `Cell()` once per column. The loop variables named `_` are unused counters.
Because the comprehensions build each row and cell separately, updating one slot
never writes into another row's list.

Lines 28–29 assign the top-left and bottom-right coordinates. Subtracting one from
each dimension gives its last valid zero-based index. Both are initially walkable
because `Cell()` defaults to `is_wall=False` and `cost=1`. A one-cell maze has the
same start and goal.

### Lines 31–37 · Expose the start and goal as properties

```python
@property
def start(self) -> Coordinate:
    return self._start

@property
def goal(self) -> Coordinate:
    return self._goal
```

`@property` lets callers read `maze.start` and `maze.goal` as attributes. Each getter
returns the corresponding stored coordinate tuple. The properties have no setters,
so assigning one directly raises `AttributeError`. As a result, ordinary endpoint
edits go through `set_endpoints()` and its checks. The leading underscores on the
backing attributes mark them as internal by convention.

### Lines 39–46 · Validate both endpoint edits before applying them

```python
def set_endpoints(self, start: Coordinate, goal: Coordinate) -> None:
    self._validate_position(start)
    self._validate_position(goal)
    if any(self.grid[row][column].is_wall for row, column in (start, goal)):
        raise ValueError("start and goal positions must be walkable")

    self._start = start
    self._goal = goal
```

The method first validates the shape, types, and bounds of the proposed start and
goal. Once both can safely index the grid, the generator expression unpacks each
coordinate and yields its wall flag. `any()` stops at the first true flag. A wall under
either proposed position raises `ValueError`. Both assignments follow all of these
checks, so a validation error preserves the previous pair.

On success only the endpoint coordinates are assigned. The cells at those positions
keep their existing costs. Equal endpoints and weighted endpoints are allowed if the
cells are walkable. Subsequent wall checks use the relocated positions. Reachability
between the endpoints is determined by a search.

### Lines 48–59 · Check the coordinate container and its components

```python
def _validate_position(self, position: Coordinate) -> None:
    if not isinstance(position, tuple) or len(position) != 2:
        raise TypeError("position must be a tuple of two integers")

    row, column = position
    if (
        isinstance(row, bool)
        or not isinstance(row, int)
        or isinstance(column, bool)
        or not isinstance(column, int)
    ):
        raise TypeError("position must be a tuple of two integers")
```

This internal method implements the runtime counterpart of the type alias. The first
`or` condition checks the container before asking for its length. If the value is
already known to be the wrong type, Python skips the length check. A tuple with more
or fewer than two items also raises `TypeError`. Only a two-item tuple reaches
`row, column = position`, which unpacks it.

The parenthesized condition checks each component. A Boolean or a non-integer
in either position raises the same `TypeError`. The method works with the supplied
values and leaves conversion to callers, such as the JSON loader converting arrays
into tuples.

### Lines 61–62 · Check the coordinate bounds

```python
if not (0 <= row < self.rows and 0 <= column < self.cols):
    raise IndexError(f"position {position} is outside the maze boundaries")
```

Each chained comparison includes zero and excludes the corresponding dimension.
Both axes must pass. If either fails, `IndexError` reports the well-formed coordinate
that cannot index this maze. This check also prevents Python's negative list indexing
from treating `-1` as the last row or column. A successful check falls through without
changing the maze.

### Lines 64–67 · Look up the stored cell

```python
def get_cell(self, position: Coordinate) -> Cell:
    self._validate_position(position)
    row, column = position
    return self.grid[row][column]
```

After validation and unpacking, the first subscript selects a row list and the
second selects its cell. The method returns that stored `Cell` reference. This works
for walls too, which lets callers inspect a wall's flag and cost.

### Lines 69–78 · Set or clear a wall

```python
def set_wall(self, position: Coordinate, is_wall: bool = True) -> None:
    cell = self.get_cell(position)
    if is_wall is True and position in (self.start, self.goal):
        raise ValueError("Cannot place a wall at the start or goal position")

    row, column = position
    if cell.is_wall is is_wall:
        return

    self.grid[row][column] = replace(cell, is_wall=is_wall)
```

The default `is_wall=True` places a wall. Passing `False` clears it. The lookup on
line 70 validates the position and obtains the original cell. The next condition uses
`is True` to test for the actual Boolean `True`, and `in` checks the two current
endpoints for a matching coordinate. Blocking an endpoint raises `ValueError` before
the grid changes. A request to clear a wall at an endpoint is permitted.

After unpacking the position, `cell.is_wall is is_wall` compares the identity of the
current Boolean and the requested value. Repeating an existing wall state takes the
bare `return` path, which returns `None` and keeps the same cell object. Identity
also prevents `1` or `0` from counting as matching Boolean flags through value equality.

Otherwise `replace(cell, is_wall=is_wall)` constructs a new cell with the requested
flag and copies the cost. It runs `Cell.__post_init__()`, so non-Boolean flags raise
`TypeError`. Python evaluates the right-hand side before replacing the grid slot.
If replacement fails, the original cell is still stored there.

### Lines 80–83 · Assign a new entry cost

```python
def set_cost(self, position: Coordinate, cost: int) -> None:
    cell = self.get_cell(position)
    row, column = position
    self.grid[row][column] = replace(cell, cost=cost)
```

This method validates the position through `get_cell()`, then replaces the cell with
one that has the given cost and the same wall flag. The `Cell` constructor rejects
non-integers, Boolean values, and nonpositive integers. Valid costs may be applied
to walls and endpoint cells. Even reassigning the same cost constructs a replacement.
The resulting value is equal to the previous one in that case.

### Lines 85–89 · Validate the source and handle a wall source

```python
def get_neighbors(self, position: Coordinate) -> list[Coordinate]:
    self._validate_position(position)
    row, column = position
    if self.grid[row][column].is_wall:
        return []
```

`list[Coordinate]` describes the returned list. The method validates the source and
unpacks its indices before inspecting the current cell. A wall source returns an
empty list immediately because a legal move must start on a walkable cell.

### Lines 91–101 · Build the legal neighbors in directional order

```python
neighbors: list[Coordinate] = []
for row_offset, column_offset in DIRECTIONS:
    neighbor_row = row + row_offset
    neighbor_column = column + column_offset
    if (
        0 <= neighbor_row < self.rows
        and 0 <= neighbor_column < self.cols
        and not self.grid[neighbor_row][neighbor_column].is_wall
    ):
        neighbors.append((neighbor_row, neighbor_column))
return neighbors
```

Line 91 starts a new result list. The `for` loop unpacks each row and column offset
in order and adds it to the source indices. The parenthesized condition checks both
bounds first. `and` short-circuits on a false condition, so the grid is indexed only
for an in-bounds candidate. A walkable candidate is appended as a coordinate tuple.
Finally the method returns the accumulated list in up, right, down, left order with
any blocked positions omitted. This query reads the grid and returns a fresh list.

### Lines 103–110 · Find the origin's neighbors and check the offset's shape

```python
def move(
    self,
    position: Coordinate,
    direction: Coordinate,
) -> Coordinate | None:
    neighbors = self.get_neighbors(position)
    if not isinstance(direction, tuple) or len(direction) != 2:
        raise TypeError("direction must be a tuple of two integers")
```

The method takes a current position and a direction offset. The union annotation
`Coordinate | None` describes either a legal destination or a blocked move. Calling
`get_neighbors()` first validates the position and gathers its legal destinations.
An invalid position therefore raises before the method checks the direction.
Lines 109–110 require a two-item tuple for the offset, using the same short-circuit
shape check as the position validator.

### Lines 112–121 · Require integer, cardinal offsets

```python
row_offset, column_offset = direction
if (
    isinstance(row_offset, bool)
    or not isinstance(row_offset, int)
    or isinstance(column_offset, bool)
    or not isinstance(column_offset, int)
):
    raise TypeError("direction must be a tuple of two integers")
if direction not in DIRECTIONS:
    raise ValueError("direction must be one of the four cardinal offsets")
```

Line 112 unpacks the tuple. The next check rejects a non-integer or Boolean component
with `TypeError`. The membership test then requires one of the four actual offsets.
For example, a diagonal `(1, 1)` or a two-step `(0, 2)` has the right types and
length and raises `ValueError` for an unsupported direction. Direction checks also
run when the source is a wall and its neighbor list is empty.

### Lines 123–125 · Return the legal destination or a blocked move

```python
row, column = position
destination = (row + row_offset, column + column_offset)
return destination if destination in neighbors else None
```

The coordinate-wise addition constructs the candidate. The conditional expression
returns the coordinate if it is in the precomputed neighbor list and `None` if it
is missing. A recognized step into a wall, outside the grid, or from a wall is
blocked this way. The method is a read-only query. The caller can use a returned
coordinate as its next position.

### Lines 127–136 · Price a legal step at the destination

```python
def get_movement_cost(
    self,
    source: Coordinate,
    destination: Coordinate,
) -> int:
    self._validate_position(source)
    self._validate_position(destination)
    if destination not in self.get_neighbors(source):
        raise ValueError("destination is not a valid neighbor of source")
    return self.get_cell(destination).cost
```

Both positions undergo type and bounds validation before checking adjacency, with
the source checked first. Even a wall source paired with an out-of-bounds destination
reaches the destination check before the neighbor lookup. The neighbor membership
test then rejects a step if either end is a wall, if both positions are the same,
or if the positions do not differ by one cardinal step. That case raises
`ValueError` for an illegal move between validated coordinates.

The valid move returns the `cost` field of the destination cell. Reversing the
move can change the price because the reverse step enters a different cell.
Starting a path costs zero, and any later step into the start or goal charges the
cost of the cell entered.
[Path cost helper](../../maze/search/cost.py)

### Lines 138–141 · Reset the grid to default cells

```python
def reset(self) -> None:
    self.grid = [
        [Cell() for _ in range(self.cols)] for _ in range(self.rows)
    ]
```

The nested list comprehension builds fresh rows of default cells using the stored
dimensions. Assigning the completed grid removes walls and restores unit costs
throughout, including at the endpoints. `self.rows`, `self.cols`, `self.start`, and
`self.goal` retain their values, so relocated endpoints still point to the same
coordinates in the rebuilt grid.

### Lines 143–144 · Capture cell references in immutable rows

```python
def snapshot(self) -> MazeSnapshot:
    return tuple(tuple(row) for row in self.grid)
```

The generator expression converts each row list into a tuple. The outer `tuple()`
consumes those row tuples and stores them in order. The containers are new and
share the existing frozen cell objects with the grid. A subsequent change replaces
a grid entry, so the snapshot still points to the original cell. The snapshot
represents grid contents only. Its geometry comes from the tuple lengths, and
endpoint locations remain with the maze.

### Lines 146–158 · Validate the snapshot's containers, dimensions, and cells

```python
def restore_snapshot(self, snapshot: MazeSnapshot) -> None:
    if not isinstance(snapshot, tuple):
        raise TypeError("snapshot must be a tuple of rows")
    if len(snapshot) != self.rows:
        raise ValueError(f"snapshot must contain {self.rows} rows")

    for row in snapshot:
        if not isinstance(row, tuple):
            raise TypeError("snapshot rows must be tuples")
        if len(row) != self.cols:
            raise ValueError(f"snapshot rows must contain {self.cols} cells")
        if any(not isinstance(cell, Cell) for cell in row):
            raise TypeError("snapshot cells must be Cell instances")
```

Lines 147–150 require a tuple with exactly the current number of rows. A container
of the wrong type raises `TypeError`. A tuple of the wrong size raises `ValueError`
with the required size in the message. Lines 152–156 apply the same pattern to each
row, using the maze's column count.

The generator expression on line 157 yields true for a value outside the `Cell`
type. `any()` stops at the first such value, which causes `TypeError`. These checks
finish before the method uses the snapshot for indexing or updates the live grid.

### Lines 160–166 · Protect current endpoints and rebuild the grid lists

```python
if any(
    snapshot[row][column].is_wall
    for row, column in (self.start, self.goal)
):
    raise ValueError("snapshot cannot place a wall at the start or goal")

self.grid = [list(row) for row in snapshot]
```

The generator expression examines the snapshot cells at the maze's current
endpoints. If either saved cell is a wall, `any()` is true and the restore is
rejected before assignment. A snapshot captured before endpoint relocation can
therefore be restored if both current positions are walkable in the saved grid.

The list comprehension converts each row back to a separate mutable list. The
outer list and rows are new, and their entries reference the same immutable cells
as the snapshot. Assigning `self.grid` installs the rebuilt grid only after all
validation succeeds. The dimensions and endpoint coordinates are preserved.

### Lines 168–179 · Encode the maze as JSON text

```python
def to_json(self) -> str:
    data = {
        "rows": self.rows,
        "cols": self.cols,
        "start": list(self.start),
        "goal": list(self.goal),
        "grid": [
            [{"is_wall": cell.is_wall, "cost": cell.cost} for cell in row]
            for row in self.grid
        ],
    }
    return json.dumps(data, sort_keys=True)
```

The dictionary collects the dimensions, endpoints, and cells. `list(self.start)`
and `list(self.goal)` turn coordinate tuples into lists that will become JSON arrays
in the same row-column order. The outer comprehension preserves row order and the
inner one creates a dictionary for each cell with two keys, `is_wall` and `cost`.
Every row and column appears in the payload, including walls and weighted endpoints.

`json.dumps()` serializes that dictionary to a string. It encodes Python lists as
arrays and the Boolean values as JSON `true` or `false`. `sort_keys=True` orders
dictionary keys consistently while keeping array order, so repeated serialization of
the same maze data yields the same string. The method only reads the live grid.

### Lines 181–192 · Decode JSON and initialize a new maze

```python
@classmethod
def from_json(cls, json_string: str) -> "Maze":
    if not isinstance(json_string, str):
        raise TypeError("json_string must be a string")

    data = json.loads(json_string)
    if not isinstance(data, dict):
        raise TypeError("maze JSON must be an object")
    if data.keys() != {"rows", "cols", "start", "goal", "grid"}:
        raise ValueError("maze JSON must contain rows, cols, start, goal, and grid")

    maze = cls(data["rows"], data["cols"])
```

`@classmethod` supplies the class as `cls`, so callers can load a maze with
`Maze.from_json(text)` without first making a maze instance. The quoted return type
is a forward reference to the class being defined. The method checks for a string
before passing it to `json.loads()`. Malformed JSON syntax raises `json.JSONDecodeError`
from the parser, a subclass of `ValueError`.

The decoded value must be a dictionary, because a JSON object is the expected
top-level shape. A JSON array or scalar raises `TypeError` here. The dictionary key
view compares with a set of required keys, so both missing and extra keys cause
`ValueError` and key order is immaterial. Once those keys exist, calling `cls`
reuses the constructor's dimension validation and allocates a new maze with an
initially open grid. The endpoint and cell data are checked next.

### Lines 194–208 · Decode and validate the endpoint arrays

```python
endpoints: dict[str, Coordinate] = {}
for name in ("start", "goal"):
    value = data[name]
    if not isinstance(value, list):
        raise TypeError(f"{name} must be an array of two integers")
    position = tuple(value)
    try:
        maze._validate_position(position)
    except TypeError as exc:
        raise TypeError(f"{name} must be an array of two integers") from exc
    except IndexError as exc:
        raise ValueError(
            f"{name} {position} is outside maze boundaries"
        ) from exc
    endpoints[name] = position
```

The dictionary will hold two named coordinate tuples. Each loop iteration looks up
its endpoint, checks that a JSON array decoded to a list, and converts the list to
a tuple. `tuple(value)` preserves the order and values of the elements. The
validator then checks tuple length, integer components, and bounds.

The `try` runs that validation. `except TypeError as exc` intercepts a type failure
and re-raises a `TypeError` with the endpoint name and expected JSON shape.
`except IndexError as exc` translates an out-of-bounds coordinate to `ValueError`
for the invalid JSON value. `from exc` records the original exception as the cause
in both cases. Only successful coordinates are recorded in `endpoints`. Their
walkability will be checked against the decoded grid at the end.

### Lines 210–221 · Check the grid's row and column counts

```python
grid_data = data["grid"]
if not isinstance(grid_data, list):
    raise TypeError("grid must be an array of rows")
if len(grid_data) != maze.rows:
    raise ValueError(f"grid must contain {maze.rows} rows")

grid: list[list[Cell]] = []
for row_data in grid_data:
    if not isinstance(row_data, list):
        raise TypeError("grid rows must be arrays")
    if len(row_data) != maze.cols:
        raise ValueError(f"grid rows must contain {maze.cols} cells")
```

The loader requires a JSON array for the whole grid and the row count must match the
constructed maze. It then allocates an empty Python list to receive validated rows.
Each row is separately checked to be an array with the correct column count. Type
errors identify non-lists, while value errors identify inconsistent lengths.
This preserves the rectangular shape the movement methods expect.

### Lines 223–234 · Rebuild the cells, install the endpoints, and return

```python
    row: list[Cell] = []
    for cell_data in row_data:
        if not isinstance(cell_data, dict):
            raise TypeError("grid cells must be objects")
        if cell_data.keys() != {"is_wall", "cost"}:
            raise ValueError("grid cells must contain is_wall and cost")
        row.append(Cell(is_wall=cell_data["is_wall"], cost=cell_data["cost"]))
    grid.append(row)

maze.grid = grid
maze.set_endpoints(endpoints["start"], endpoints["goal"])
return maze
```

Inside the row loop, line 223 makes a fresh row. Each cell must decode to an object
with exactly the two field names. The `Cell(...)` call constructs a new cell and
enforces its wall and cost rules. An invalid flag or cost type raises `TypeError`,
and a nonpositive integer cost raises `ValueError`. A successfully built cell is
appended to the current row, which is appended to `grid` only after all cells in
that row are built.

After both loops finish, line 232 installs the reconstructed grid. Line 233 calls
`set_endpoints()` after installation so it checks walkability against the loaded
walls. This accepts walls at the default corners when the saved endpoints were
relocated, and raises `ValueError` if a saved endpoint is walled. Line 234 returns
the new maze only after those checks succeed.

## Practical Examples

### Check positions by reading cells

```python
from maze.cell import Cell
from maze.maze import Maze

maze = Maze(3, 4)
assert maze.get_cell((0, 0)) == Cell()
assert maze.get_cell((2, 3)) == Cell()

for position in ([1, 2], (True, 2), (0, 4), (-1, 0)):
    try:
        maze.get_cell(position)
    except (TypeError, IndexError) as error:
        print(position, type(error).__name__)
```

```text
[1, 2] TypeError
(True, 2) TypeError
(0, 4) IndexError
(-1, 0) IndexError
```

The first two invalid positions fail the type checks. The last two have the right
shape and component types but fall outside the three rows and four columns.

### Find neighbors and price a move in a weighted grid

```text
S # .
. X #
. W G
```

For `X = (1, 1)`, calculate the candidates in order. Up gives `(0, 1)` and right
gives `(1, 2)`, both walls. Down gives `(2, 1)` and left gives `(1, 0)`, both
walkable. The resulting list is `[(2, 1), (1, 0)]`.

```python
from maze.maze import Maze

maze = Maze(3, 3)
maze.set_wall((0, 1))
maze.set_wall((1, 2))
maze.set_cost((1, 1), 4)
maze.set_cost((2, 1), 7)
maze.set_cost(maze.goal, 5)

current = (1, 1)
assert maze.get_neighbors(current) == [(2, 1), (1, 0)]
assert maze.move(current, (-1, 0)) is None
assert maze.move(current, (1, 0)) == (2, 1)
assert maze.get_movement_cost(current, (2, 1)) == 7
assert maze.get_movement_cost((2, 1), current) == 4
assert maze.get_movement_cost((2, 1), maze.goal) == 5
```

Entering `W` costs 7, while returning to `X` costs 4. Continuing from `W` to
`G` would make the two-move trip from `X` cost `7 + 5 = 12`.

### Save, reset, and restore a grid

```python
from maze.maze import Maze

maze = Maze(2, 3)
maze.set_endpoints((0, 1), (1, 1))
maze.set_wall((0, 0))
maze.set_cost((1, 0), 5)
saved = maze.snapshot()

maze.set_cost((1, 0), 9)
assert saved[1][0].cost == 5
maze.reset()
assert not maze.get_cell((0, 0)).is_wall
assert maze.get_cell((1, 0)).cost == 1
assert (maze.start, maze.goal) == ((0, 1), (1, 1))

maze.set_endpoints((0, 1), (1, 2))
maze.restore_snapshot(saved)
assert maze.snapshot() == saved
assert maze.get_cell((0, 0)).is_wall
assert maze.get_cell((1, 0)) is saved[1][0]
assert (maze.start, maze.goal) == ((0, 1), (1, 2))
```

The saved cost remains 5 after the edit. Reset clears the wall and restores
the unit cost. Restore brings back the saved wall and weight, and the current
goal remains at `(1, 2)` because that position is walkable in the saved grid.

### Round-trip a maze through JSON

```python
from maze.maze import Maze

original = Maze(3, 3)
serialized = original.to_json()
restored = Maze.from_json(serialized)

assert restored.to_json() == original.to_json()
assert restored is not original
```

The loader reconstructs the dimensions, every cell value, and both endpoints.
Serializing those equal values with the same key sorting produces equal strings.
The result is a distinct maze instance. The same round trip also preserves
relocated endpoints, custom costs, and a wall at a vacated corner.

```python
from maze.maze import Maze

original = Maze(2, 3)
original.set_endpoints((0, 1), (1, 1))
original.set_wall((0, 0))
original.set_wall((1, 2))
original.set_cost(original.goal, 6)

restored = Maze.from_json(original.to_json())
assert (restored.start, restored.goal) == ((0, 1), (1, 1))
assert restored.get_cell((0, 0)).is_wall
assert restored.get_movement_cost((1, 0), restored.goal) == 6
assert restored.to_json() == original.to_json()
```

## Edge Cases

| Operation or input | Result |
| --- | --- |
| `Maze(0, 4)` or `Maze(3, -1)` | `ValueError` for a nonpositive dimension. |
| `Maze(True, 4)` or `Maze(3, 4.0)` | `TypeError` for an invalid dimension type. |
| `Maze(1, 1)` | Both endpoints are `(0, 0)`. There are no neighbors, and placing a wall there raises `ValueError`. |
| `set_endpoints()` with a wall or out-of-bounds coordinate | Wall requests raise `ValueError`. Bounds errors raise `IndexError`. Both original endpoints are preserved. |
| `move()` with a legal offset into a wall | Returns `None`. A well-formed offset outside `DIRECTIONS` raises `ValueError`. |
| `get_movement_cost()` between two valid positions without a legal step | Raises `ValueError`, including for a wall source or a same-cell move. |
| `restore_snapshot()` with a list, a row containing a non-cell, or the wrong size | Raises `TypeError` for the invalid container or entry type and `ValueError` for the invalid size. If a saved wall covers a current endpoint, it raises `ValueError`. |
| `Maze.from_json("{")` | The parser raises `json.JSONDecodeError`. |
| A JSON endpoint `[true, 0]` or `[-1, 0]` | The Boolean component raises `TypeError`. The negative row raises `ValueError` through the JSON loader. |
| A JSON grid with an extra cell key, a cost of zero, or a wall at a saved endpoint | Raises `ValueError`. A cell with `"cost": true` raises `TypeError` through the cell constructor. |

For manual edits, two individually valid endpoints may still lie in different
connected regions. A search can report an unreachable goal in that situation.
Generated mazes keep a protected route. [Maze tests](../../tests/test_maze.py) ·
[Maze generation](generation.md)

## Design Decisions

- **Frozen cells inside mutable lists.** A wall or cost edit replaces one value
  without rebuilding the whole grid. A snapshot can reuse the old cell references
  because ordinary edits construct replacements. With mutable cells, a reusable
  snapshot would need copies of the old field values.
- **Validation at the relevant layer.** `Cell` checks the two fields it owns.
  `Maze` checks positions, dimensions, and movement rules. The JSON loader checks
  its data shape and then calls those model operations for the shared rules.
- **Two forms of persistence.** A snapshot is a reusable copy of grid references
  for a compatible in-memory maze. During restore, the receiving maze checks
  its current endpoints against the saved grid. JSON includes the saved endpoint
  positions and rebuilds an independent maze.

### Time and space complexity

Let `R` be the row count, `C` the column count, `N = R × C` the number of cells, and
`B` the size of a JSON string in characters. The bounds below assume an ordinary
valid grid, bounded-size integers, constant-time list indexing, and standard JSON
encoding and parsing of this schema. Space counts newly allocated containers and
the result, excluding objects already supplied to a method.

| Operation | Time | Additional space and reason |
| --- | --- | --- |
| `Maze(R, C)` and `reset()` | `Θ(N)` | `Θ(N)` for new row lists and cells. |
| `start`, `goal`, `set_endpoints()`, `get_cell()`, `set_wall()`, `set_cost()` | `O(1)` | `O(1)`. The operations inspect at most two endpoint positions or replace one cell. |
| `get_neighbors()`, `move()`, `get_movement_cost()` | `O(1)` | `O(1)`. The direction tuple and neighbor list have at most four entries, even when a query checks adjacency again. |
| `snapshot()` | `Θ(N)` | `Θ(N)` tuple slots for references to existing cells. |
| Successful `restore_snapshot()` | `Θ(N)` | `Θ(N)` new list slots. It scans the supplied rows and cells, then copies their references into new lists. |
| `to_json()` | `Θ(N + B)` | `Θ(N + B)` for the data containers and output text. Key sorting is bounded per object since the top-level object has five keys and each cell has two. |
| Successful `from_json()` | `Θ(N + B)` | `Θ(N + B)` for the decoded data and grids. It constructs the default grid and builds the final one, so both can be present before assignment. |

Early validation errors may stop the work before a full grid scan. A successful
neighbor query examines a fixed-size neighborhood regardless of maze dimensions.

## Key Takeaways

`Maze` manages validated positions and legal cardinal moves over a grid of frozen
cells. It charges movement on entry, replaces cells for edits, and keeps endpoint
validation in the model. Snapshots capture the grid for reuse, and JSON serializes
the grid together with the dimensions and endpoints.
