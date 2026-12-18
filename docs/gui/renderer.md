# Tkinter Canvas Renderer

Follow the walkthrough alongside [maze/gui/renderer.py](../../maze/gui/renderer.py).

## Overview

The renderer turns the maze model and completed search records into Canvas
items. `draw_maze()` draws the current cells and labels. `draw_solution_path()`
draws one outline per coordinate in a supplied route. `draw_search_event()`
updates the exploration outline for one cell. The [window](window.md) owns
the Canvas, chooses when to redraw it, and controls the order of playback.

A Canvas is a widget that keeps drawing items such as rectangles and text.
Tags let the renderer select related items by name. The base grid, solution
outlines, and exploration outlines are separate items, so the window can
clear exploration at the end of playback while keeping the displayed maze.
The search algorithms determine the route and event order before the renderer
receives them. [Maze](../core/maze.md) · [Search events](../search/events.md) ·
[Search result](../search/result.md)

## Imports and Dependencies

| Import | Role |
| --- | --- |
| `annotations` from `__future__` | Postpones annotation evaluation so the type name `Canvas` need not be defined at module import time. |
| `typing.TYPE_CHECKING` | Guards an import intended for static type analysis. It is false during normal execution. |
| `Coordinate` | Describes the maze's zero-based `(row, column)` pairs, including each point of a solution path. [Coordinates](../core/coordinates.md) |
| `Maze` | Supplies dimensions, endpoints, and cell reads, and is used in the runtime input checks. [Maze](../core/maze.md) |
| `calculate_path_cost` | Checks the cells and steps of a nonempty route using the maze's movement rules. The renderer uses the validation, so the returned total is discarded. [Path cost](../search/cost.md) |
| `SearchEvent` and `SearchEventType` | Supply the event's runtime type and the enum members used to select an outline color. [Search events](../search/events.md) |
| `tkinter.Canvas` | Supplies the type annotation when a type checker follows the guarded import. At runtime the renderer can use any object that provides the Canvas methods it calls, including the test fake. |

## Line-by-Line Explanation

### Lines 1–3 · Describe the module and postpone annotations

```python
"""Draw maze cells, search events, and solution paths on a Canvas."""

from __future__ import annotations
```

The first string is the module docstring. The future import changes how the
module treats annotations, so defining a function with `canvas: Canvas`
does not look up that name immediately. This works with the guarded import
on lines 12–13.

### Lines 5–13 · Bind model and event names and guard the Canvas import

```python
from typing import TYPE_CHECKING

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType

if TYPE_CHECKING:
    from tkinter import Canvas
```

The `from ... import ...` statements bind the names directly. The renderer
uses `Maze` and `SearchEvent` to check inputs, `SearchEventType` to choose
an event color, and `calculate_path_cost` to check route legality.
`Coordinate` describes the path elements in the drawing signature.

A type checker follows the `TYPE_CHECKING` branch to resolve `Canvas`.
At runtime the body is skipped. Importing this module and calling its
functions with a fake Canvas therefore requires no Tkinter initialization.

### Lines 16–29 · Define the palette and Canvas item tags

```python
NORMAL_COLOR = "#ffffff"
WALL_COLOR = "#374151"
WEIGHTED_COLOR = "#fbbf24"
START_COLOR = "#2563eb"
GOAL_COLOR = "#15803d"
GRID_COLOR = "#9ca3af"
TEXT_COLOR = "#111827"
ENDPOINT_TEXT_COLOR = "#ffffff"
PATH_COLOR = "#8b5cf6"
PATH_TAG = "solution-path"
DISCOVERED_COLOR = "#0891b2"
EXPANDED_COLOR = "#ea580c"
GOAL_FOUND_COLOR = "#16a34a"
SEARCH_TAG = "search-exploration"
```

These assignments bind string values at module import time. Uppercase names
mark constants by convention. A string of the form `#rrggbb` gives the red,
green, and blue intensities for a Canvas color. The two tag constants are
names used to find drawing items later.

| Constant | Where it is used |
| --- | --- |
| `NORMAL_COLOR` | White fill for ordinary non-endpoint walkable cells. |
| `WALL_COLOR` | Dark slate fill for walls. |
| `WEIGHTED_COLOR` | Amber fill for non-endpoint walkable cells whose cost exceeds 1. |
| `START_COLOR` | Blue fill for the start, including a shared start/goal cell. |
| `GOAL_COLOR` | Green fill for a distinct goal cell. |
| `GRID_COLOR` | Gray outline for every base cell rectangle. |
| `TEXT_COLOR` | Dark text for a weighted cell's numeric label. |
| `ENDPOINT_TEXT_COLOR` | White text for `S`, `G`, or `S/G` and any cost displayed with it. |
| `PATH_COLOR` | Purple solution outline. |
| `PATH_TAG` | Group name for all solution outlines, used to clear or replace the whole route. |
| `DISCOVERED_COLOR` | Teal outline for a discovered cell. |
| `EXPANDED_COLOR` | Orange outline for an expanded cell. |
| `GOAL_FOUND_COLOR` | Green outline for the goal-found event, distinct from the goal cell's base fill. |
| `SEARCH_TAG` | Group name for all exploration outlines, shared with the window for cleanup. |

Named values let the drawing code refer to a visual role such as `WALL_COLOR`.
Sharing `SEARCH_TAG` with the window also makes drawing and cleanup agree
on the same item group.

### Lines 32–39 · Declare and validate a base-maze draw

```python
def draw_maze(canvas: Canvas, maze: Maze, *, cell_size: int = 32) -> None:
    """Draw the current maze state on a Tkinter Canvas."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze")
    if isinstance(cell_size, bool) or not isinstance(cell_size, int):
        raise TypeError("cell_size must be an integer")
    if cell_size <= 0:
        raise ValueError("cell_size must be positive")
```

The function needs a drawing target and a maze to read. The bare `*` makes
`cell_size` keyword-only, and `= 32` supplies the default side length in
pixels. `-> None` describes a procedure that draws by making calls on the
Canvas. The `Canvas` annotation documents the expected widget API.

`isinstance(maze, Maze)` accepts a maze instance or subclass. The next test
explicitly rejects Booleans because they are also instances of `int` in
Python. Other nonintegers raise `TypeError` too. A zero or negative integer
raises `ValueError`. All these checks run before any Canvas item is deleted.

### Lines 41–44 · Clear the old drawing and configure the full extent

```python
width = maze.cols * cell_size
height = maze.rows * cell_size
canvas.delete("all")
canvas.configure(width=width, height=height, scrollregion=(0, 0, width, height))
```

Columns set the horizontal extent and rows set the vertical extent.
`delete("all")` removes all items in the Canvas, including an old maze and
its overlays. The Canvas widget itself is reused. `configure()` requests
the calculated widget dimensions and sets the scroll region to the whole
maze. The window can then cap the visible width and height while retaining
this full scrollable region. [Viewport sizing](window.md#line-by-line-explanation)

### Lines 46–49 · Visit each cell in row-major order

```python
for row in range(maze.rows):
    for col in range(maze.cols):
        position = (row, col)
        cell = maze.get_cell(position)
```

The outer loop counts rows from the top. The inner loop counts columns from
the left for each row. `range(n)` supplies indices from zero through `n - 1`.
The tuple `position` is passed to the model, and `cell` refers to the stored
cell whose wall status and cost determine its appearance.

### Lines 51–62 · Choose one fill and a possible label

```python
if position == maze.start and position == maze.goal:
    fill, label = START_COLOR, "S/G"
elif position == maze.start:
    fill, label = START_COLOR, "S"
elif position == maze.goal:
    fill, label = GOAL_COLOR, "G"
elif cell.is_wall:
    fill, label = WALL_COLOR, None
elif cell.cost > 1:
    fill, label = WEIGHTED_COLOR, str(cell.cost)
else:
    fill, label = NORMAL_COLOR, None
```

Every iteration takes exactly one branch. Each assignment unpacks the fill
color and label into two local names. The first condition checks both
endpoints so a shared start and goal get one blue cell and the combined
`S/G` label. A separate start or goal receives its own palette and letter.
Using the current endpoint coordinates supports relocated endpoints.

After the endpoint cases, a wall uses the dark fill and `None` for the
label, even if the model stores a cost above 1 on that wall. A walkable
non-endpoint cell with a cost above 1 uses the weighted fill and the cost
converted to text with `str()`. The remaining cells use the normal fill and
have no label.

### Lines 64–68 · Convert the cell indices into rectangle coordinates

```python
x0 = col * cell_size
y0 = row * cell_size
x1 = x0 + cell_size
y1 = y0 + cell_size
canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=GRID_COLOR)
```

The Maze indexes a position in `(row, column)` order and a Canvas drawing
command takes `(x, y)` pairs. The column sets `x` because both increase to
the right. The row sets `y` because both increase down. Multiplying by the
cell size converts a grid index to an offset from the Canvas origin. Adding
one cell size to each start coordinate gives the opposite corner.

The rectangle uses those two corners, a cell-specific interior fill, and
the shared gray grid outline. For example, at cell size 20, `(row=1, col=2)`
becomes `(x0, y0, x1, y1) = (40, 20, 60, 40)`.

### Lines 70–79 · Center the text and show weighted endpoint costs

```python
if label is not None:
    endpoint = position == maze.start or position == maze.goal
    if endpoint and cell.cost > 1:
        label = f"{label}\n{cell.cost}"
    canvas.create_text(
        x0 + cell_size / 2,
        y0 + cell_size / 2,
        text=label,
        fill=ENDPOINT_TEXT_COLOR if endpoint else TEXT_COLOR,
    )
```

`is not None` skips cells without a label. For a labeled cell, the
`endpoint` flag determines whether to show an endpoint cost and which text
color to use. If the cell is an endpoint and its cost is above 1, the
f-string inserts a newline between the endpoint label and its stored cost.
This also works for `S/G`. A start label can display a stored weight even
though a search does not charge for its initial position.

Adding half a cell to both starting offsets gives the cell center. True
division with `/` allows fractional centers for odd sizes, such as
`(3.5, 3.5)` in a single cell of size 7. `create_text()` draws at the center
using its default centered anchor. The conditional expression selects white
for endpoint text and dark text for a weighted non-endpoint cell.

### Lines 82–97 · Declare and validate a solution-overlay draw

```python
def draw_solution_path(
    canvas: Canvas,
    maze: Maze,
    path: tuple[Coordinate, ...],
    *,
    cell_size: int = 32,
) -> None:
    """Highlight a valid solution path without changing the maze drawing."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze")
    if isinstance(cell_size, bool) or not isinstance(cell_size, int):
        raise TypeError("cell_size must be an integer")
    if cell_size <= 0:
        raise ValueError("cell_size must be positive")
    if not isinstance(path, tuple):
        raise TypeError("path must be a tuple")
```

`tuple[Coordinate, ...]` describes an ordered tuple of any length whose
items are coordinates. The search result supplies this style of path.
The size has the same keyword-only default as the base draw. The maze and
size checks apply first, then the path must be a tuple at runtime. For
example, a list of coordinate pairs raises `TypeError` here even if it
describes a valid route.

### Lines 99–105 · Validate the route before replacing any items

```python
if path:
    try:
        calculate_path_cost(maze, path)
    except IndexError:
        raise ValueError("path is outside the maze") from None
    if path[0] != maze.start or path[-1] != maze.goal:
        raise ValueError("path must run from start to goal")
```

An empty tuple is falsey and skips route validation. For a nonempty path,
`calculate_path_cost()` checks every coordinate and step, including
walkability and adjacency. The total is unused because this operation draws
the supplied path. `except IndexError` converts a bounds failure into the
renderer-facing `ValueError` message. `from None` hides the implicit
exception chain in the traceback. Type errors and value errors from other
path checks propagate.

After those checks, indexing `path[0]` and `path[-1]` reads the first and
last coordinates. Both must match the current maze endpoints. A partial
legal path therefore raises `ValueError` here. All these checks precede
clearing the previous solution overlay.

### Lines 107–118 · Clear and draw the solution outlines

```python
canvas.delete(PATH_TAG)
inset = min(3, cell_size // 4)
outline_width = min(3, max(1, cell_size // 8))
for row, col in path:
    x0 = col * cell_size + inset
    y0 = row * cell_size + inset
    x1 = (col + 1) * cell_size - inset
    y1 = (row + 1) * cell_size - inset
    canvas.create_rectangle(
        x0, y0, x1, y1,
        fill="", outline=PATH_COLOR, width=outline_width, tags=PATH_TAG,
    )
```

The tag deletion clears any older solution rectangles as a group. Integer
floor division `//` derives the inset and line width from the cell size.
The inset is at most 3 pixels, and the outline width stays between 1 and 3.
For size 20 the values are 3 and 2. Very small cells have a smaller inset.

The loop unpacks each path coordinate and moves the rectangle's four edges
inward by the inset. `fill=""` leaves the interior unfilled. The outline
color and width mark the route, and `tags=PATH_TAG` makes the new rectangle
part of the same group for the next call. The method draws one rectangle per
coordinate, including the endpoints. The base rectangles and text items
stay in place. An empty tuple still deletes the old route and then draws
zero replacements.

### Lines 121–136 · Declare and validate a search-event draw

```python
def draw_search_event(
    canvas: Canvas,
    maze: Maze,
    event: SearchEvent,
    *,
    cell_size: int = 32,
) -> None:
    """Replace one cell's exploration outline for a recorded search event."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze")
    if not isinstance(event, SearchEvent):
        raise TypeError("event must be a SearchEvent")
    if isinstance(cell_size, bool) or not isinstance(cell_size, int):
        raise TypeError("cell_size must be an integer")
    if cell_size <= 0:
        raise ValueError("cell_size must be positive")
```

The additional required parameter is a `SearchEvent`, which carries the
event type and cell coordinate. The function verifies that type at runtime,
so a plain tuple or dictionary representing an event would raise
`TypeError`. The model and size checks protect the same inputs as in the
other drawing functions. A valid call produces a change to the Canvas at
one coordinate.

### Lines 138–146 · Check the position, wall, and goal semantics

```python
row, col = event.position
try:
    cell = maze.get_cell(event.position)
except IndexError:
    raise ValueError("event is outside the maze") from None
if cell.is_wall:
    raise ValueError("event cannot mark a wall")
if event.event_type == SearchEventType.GOAL_FOUND and event.position != maze.goal:
    raise ValueError("goal event must mark the goal")
```

Line 138 unpacks the coordinate into the names needed for the tag and the
geometry. `SearchEvent` validates the pair's shape when constructed. The
maze lookup then checks it against this grid. An out-of-bounds position
raises `IndexError` in the lookup, which the renderer translates into
`ValueError` with a direct message. A wall cell is rejected separately.

The final condition tests the position against the maze's actual goal
when the event is `GOAL_FOUND`. A discovery or expansion can mark any
walkable position. These guards finish before the function touches the
Canvas, so an invalid event leaves existing indicators intact.

### Lines 148–153 · Select the color and identify the affected cell

```python
color = {
    SearchEventType.DISCOVERED: DISCOVERED_COLOR,
    SearchEventType.EXPANDED: EXPANDED_COLOR,
    SearchEventType.GOAL_FOUND: GOAL_FOUND_COLOR,
}[event.event_type]
cell_tag = f"search-cell-{row}-{col}"
```

The dictionary literal maps each event member to its outline color.
The subscript after `}` immediately looks up the event's type. A
`DISCOVERED` event marks a coordinate that first entered the search,
`EXPANDED` shows neighbor processing, and `GOAL_FOUND` marks selection
of the goal. The route itself is drawn separately.

The f-string creates a stable tag for that coordinate. Repeated events at
`(0, 1)` all use `search-cell-0-1`, so the renderer can update that one
indicator without clearing exploration elsewhere.

### Lines 154–166 · Replace the previous indicator at that coordinate

```python
inset = min(3, cell_size // 4)
outline_width = min(3, max(1, cell_size // 8))
canvas.delete(cell_tag)
canvas.create_rectangle(
    col * cell_size + inset,
    row * cell_size + inset,
    (col + 1) * cell_size - inset,
    (row + 1) * cell_size - inset,
    fill="",
    outline=color,
    width=outline_width,
    tags=(SEARCH_TAG, cell_tag),
)
```

The size calculations match the solution overlay. `delete(cell_tag)`
removes any existing item with that position's tag. The new outline has
two tags. `SEARCH_TAG` lets the window remove the exploration group at
once, and `cell_tag` lets the next event replace just this rectangle.
The unfilled interior lets the base cell drawing show through.
The call only changes Canvas items. The `Cell` model and any separately
tagged solution outlines remain in place.

## Execution Examples

The examples pass a `Mock` as the drawing target and check the calls the
renderer would issue. They require no graphical window.

### Draw a small rectangular maze

```text
          column 0  column 1  column 2
row 0        S         5         .
row 1        #         .         G
```

Here `.` is an ordinary cell and `#` is a wall. At size 20 the whole drawing
is 60 by 40 pixels. Every cell has a gray outline.

| Position | Rectangle bounds | Fill and text |
| --- | --- | --- |
| `(0, 0)` | `(0, 0, 20, 20)` | Blue, white `S` centered at `(10, 10)`. |
| `(0, 1)` | `(20, 0, 40, 20)` | Amber, dark `5` centered at `(30, 10)`. |
| `(0, 2)` | `(40, 0, 60, 20)` | White, no label. |
| `(1, 0)` | `(0, 20, 20, 40)` | Dark slate, no label. |
| `(1, 1)` | `(20, 20, 40, 40)` | White, no label. |
| `(1, 2)` | `(40, 20, 60, 40)` | Green, white `G` centered at `(50, 30)`. |

```python
from unittest.mock import Mock, call

from maze.gui.renderer import draw_maze
from maze.maze import Maze

maze = Maze(2, 3)
maze.set_cost((0, 1), 5)
maze.set_wall((1, 0))
canvas = Mock()

draw_maze(canvas, maze, cell_size=20)
canvas.delete.assert_called_once_with("all")
canvas.configure.assert_called_once_with(width=60, height=40, scrollregion=(0, 0, 60, 40))
assert canvas.create_rectangle.call_count == 6
assert canvas.create_text.call_args_list == [
    call(10, 10, text="S", fill="#ffffff"),
    call(30, 10, text="5", fill="#111827"),
    call(50, 30, text="G", fill="#ffffff"),
]
```

### Draw a shared, weighted start and goal

```text
+----------+
|   S/G    |
|    11    |
+----------+
```

The following example issues one blue rectangle and one centered two-line label.
The solution for zero moves is a tuple containing the shared coordinate. Its
outline uses an inset of 1 at this size.

```python
from unittest.mock import Mock

from maze.gui.renderer import draw_maze, draw_solution_path
from maze.maze import Maze

maze = Maze(1, 1)
maze.set_cost(maze.start, 11)
canvas = Mock()

draw_maze(canvas, maze, cell_size=7)
canvas.create_rectangle.assert_called_once_with(0, 0, 7, 7, fill="#2563eb", outline="#9ca3af")
canvas.create_text.assert_called_once_with(3.5, 3.5, text="S/G\n11", fill="#ffffff")

draw_solution_path(canvas, maze, (maze.start,), cell_size=7)
canvas.create_rectangle.assert_called_with(
    1, 1, 6, 6, fill="", outline="#8b5cf6", width=1, tags="solution-path"
)
```

### Update exploration and draw the final route

Use the rectangular grid above. Discovering `(0, 1)` adds a teal inset
outline at `(23, 3, 37, 17)`. Expanding that cell removes the same tag
and places an orange outline at the same coordinates. A goal event adds
a green outline at `(43, 23, 57, 37)`. Clearing `SEARCH_TAG` removes
the exploration group.

The route below enters the upper-right cell before moving down to the goal.
The weighted label in the upper-middle cell remains part of the base drawing.

```text
S --> 5 --> .
            |
#     .     G
```

```python
from unittest.mock import Mock, call

from maze.gui.renderer import SEARCH_TAG, draw_maze, draw_search_event, draw_solution_path
from maze.maze import Maze
from maze.search.events import SearchEvent, SearchEventType

maze = Maze(2, 3)
maze.set_cost((0, 1), 5)
maze.set_wall((1, 0))
canvas = Mock()
draw_maze(canvas, maze, cell_size=20)

draw_search_event(canvas, maze, SearchEvent(SearchEventType.DISCOVERED, (0, 1)), cell_size=20)
draw_search_event(canvas, maze, SearchEvent(SearchEventType.EXPANDED, (0, 1)), cell_size=20)
draw_search_event(canvas, maze, SearchEvent(SearchEventType.GOAL_FOUND, maze.goal), cell_size=20)

assert canvas.create_rectangle.call_args_list[6:] == [
    call(23, 3, 37, 17, fill="", outline="#0891b2", width=2, tags=(SEARCH_TAG, "search-cell-0-1")),
    call(23, 3, 37, 17, fill="", outline="#ea580c", width=2, tags=(SEARCH_TAG, "search-cell-0-1")),
    call(43, 23, 57, 37, fill="", outline="#16a34a", width=2, tags=(SEARCH_TAG, "search-cell-1-2")),
]
assert canvas.delete.call_args_list[1:] == [
    call("search-cell-0-1"), call("search-cell-0-1"), call("search-cell-1-2")
]

canvas.delete(SEARCH_TAG)
path = ((0, 0), (0, 1), (0, 2), (1, 2))
draw_solution_path(canvas, maze, path, cell_size=20)
assert [entry.args for entry in canvas.create_rectangle.call_args_list[-4:]] == [
    (3, 3, 17, 17), (23, 3, 37, 17), (43, 3, 57, 17), (43, 23, 57, 37)
]
assert all(
    entry.kwargs == {"fill": "", "outline": "#8b5cf6", "width": 2, "tags": "solution-path"}
    for entry in canvas.create_rectangle.call_args_list[-4:]
)

draw_solution_path(canvas, maze, (), cell_size=20)
canvas.delete.assert_called_with("solution-path")
assert canvas.create_rectangle.call_count == 13
```

The final call with an empty tuple asks the Canvas to delete the route tag
and creates no new rectangles. The recorded count includes six base
rectangles, three exploration draw calls, and four path draw calls. A real
Canvas removes the tagged items when requested, so the draw-call count is
different from the number of rectangles still on the Canvas.

## Edge Cases

| Input or operation | Behavior |
| --- | --- |
| A value outside the `Maze` type or a noninteger `cell_size`, including a Boolean | Raises `TypeError` before drawing. A nonpositive integer size raises `ValueError`. |
| An endpoint also has a weight | The endpoint color takes precedence. Its label includes a newline and the stored cost if it exceeds 1. |
| Path is `()` | Clears only the solution tag after validating the maze, size, and container. |
| A nonempty path is malformed or has an illegal move | Path validation raises before clearing the old solution. An out-of-bounds coordinate is reported as `ValueError`. |
| A legal walk begins or ends at a different coordinate than the maze endpoints | Raises `ValueError` before drawing the replacement path. |
| A search event is outside the grid, at a wall, or reports a different goal position | Raises `ValueError` before any previous indicator is removed. |
| A later event arrives for the same cell | The per-cell tag removes the previous outline for that position. |
| Maze is redrawn during a successful regeneration | `delete("all")` clears the old grid and overlays. The window cancels playback first so obsolete callbacks cannot draw on the new grid. |

## Design Decisions

The model provides the values used to draw each cell. Both kinds of overlay
are unfilled rectangles over that base drawing. The renderer can replace
one exploration marker or clear an entire category using tags, without
editing a maze cell or rerunning the search. It validates a supplied route
before clearing the previous one, and does the same for individual events.

The number of base draw calls scales with the number of grid cells.
Solution drawing checks and draws one entry per path coordinate. An
individual search event requests one cell lookup, one tagged deletion,
and one rectangle. Playback scheduling belongs to the [window](window.md).

### Headless renderer tests

`FakeCanvas` records configuration calls, rectangles, text positions, and
deletions. It simulates clearing all items and removing rectangles by tag,
so the tests can check both the requested calls and which outlines would
remain. The tests assert geometry, label text, colors, scroll regions,
overlay replacement, and preservation of the maze snapshot. Invalid
inputs are checked against the previous Canvas state, and an import test
loads the renderer with Tkinter unavailable. This makes the rendering
contract testable without a display. [Renderer tests](../../tests/test_gui_renderer.py)

## Key Takeaways

Base drawing converts maze rows and columns into Canvas rectangles and
labels. Solution paths and search events are validated and drawn as
separately tagged outlines. The renderer reads the model and updates the
Canvas, while the window manages when those operations happen.
