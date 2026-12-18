# Tkinter Window and Search Playback

Follow the walkthrough alongside [maze/gui/window.py](../../maze/gui/window.py).

## Overview

The window connects the user's controls to maze generation, search, and drawing.
It converts entry text into generation options and keeps the most recent valid
maze. When the user runs a search, the window instantiates the selected algorithm
and times its call on that maze. After the search returns, the window plays the
recorded events one at a time. The timing and path measurements come from the
completed search, while the playback controls govern only how that result is shown.

`maze.app.main()` calls `launch_window()`. Inside the window, generation and
search are model operations, the renderer translates their outputs into drawing
items, and Tk's event loop dispatches interaction and playback callbacks.
[Application entry point](../../maze/app.py) · [Maze generation](../core/generation.md) ·
[Search result](../search/result.md) · [Canvas renderer](renderer.md)

```mermaid
flowchart LR
    User --> Window["Window controls and callbacks"]
    Window -->|generation settings| Generator["generate_maze()"]
    Generator --> Model["Current Maze"]
    Window -->|selected search class| Timer["measure_search_execution()"]
    Model --> Timer
    Timer -->|search call| Search["Selected algorithm"]
    Search -->|SearchResult| Timer
    Timer -->|result and elapsed seconds| Playback["Window playback"]
    Model -->|base grid| Renderer["Renderer"]
    Playback -->|events and final path| Renderer
    Playback -->|statistics and status| Label["Result label"]
    Renderer --> Canvas
```

## Imports and Dependencies

| Import | Why the window needs it |
| --- | --- |
| `generate_maze` | Constructs a new maze from parsed controls and enforces model-level rules for dimensions, probabilities, cost, and seed. [Generation](../core/generation.md) |
| `SEARCH_TAG` | Identifies the group of exploration outlines the window clears when starting or finishing playback. [Renderer](renderer.md) |
| `draw_maze` | Replaces the base drawing after successful generation. |
| `draw_search_event` | Updates one exploration outline for one recorded event. |
| `draw_solution_path` | Clears the route overlay when given an empty tuple and draws the final route on success. |
| `Maze` | Describes the current model in the closure's state annotations and in the stored search tuple. [Maze](../core/maze.md) |
| `AStarSearch` | Supplies the selectable A* implementation. [A*](../astar.md) |
| `BreadthFirstSearch` | Supplies BFS, the default search selection. [BFS](../bfs.md) |
| `DepthFirstSearch` | Supplies the selectable DFS implementation. [DFS](../dfs.md) |
| `GreedyBestFirstSearch` | Supplies the selectable Greedy Best-First implementation. [Greedy Best-First](../greedy.md) |
| `SearchResult` | Describes the value the formatter and playback state receive from a search. [Search result](../search/result.md) |
| `measure_search_execution` | Calls the selected algorithm and returns its result with elapsed seconds. [Search timing](../search/timing.md) |
| `UniformCostSearch` | Supplies the selectable UCS implementation. [UCS](../ucs.md) |
| `tkinter as tk` | Imported inside `launch_window()` for the root window, frames, entries, labels, buttons, Canvas, and scrollbars. |
| `ttk` from `tkinter` | Also imported inside `launch_window()`, for the themed combobox widgets. |

The local GUI imports keep this module importable when no display is needed.
The renderer's Canvas import is guarded separately for type checking.

## Line-by-Line Explanation

### Lines 1–12 · Module docstring and application imports

```python
"""Launch the Tkinter maze viewer with generation and search controls."""

from maze.generation import generate_maze
from maze.gui.renderer import SEARCH_TAG, draw_maze, draw_search_event, draw_solution_path
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.bfs import BreadthFirstSearch
from maze.search.dfs import DepthFirstSearch
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.result import SearchResult
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch
```

The docstring states the module's responsibilities. Each `from ... import ...`
statement binds the listed names directly. The search names are classes that
can later be instantiated, the renderer names are functions and a tag value,
and the model and result names describe the types of data passed between
them. No root or widget is built at this stage.

### Lines 15–27 · Define the size limits, animation speeds, and algorithm mapping

```python
MAX_MAZE_CELLS = 2500
MAX_VIEWPORT_WIDTH = 800
MAX_VIEWPORT_HEIGHT = 600
CELL_SIZE = 32
ANIMATION_DELAY_MS = 20
ANIMATION_SPEEDS = {"Slow": 150, "Normal": ANIMATION_DELAY_MS, "Fast": 5}
ALGORITHMS = {
    "BFS": BreadthFirstSearch,
    "DFS": DepthFirstSearch,
    "UCS": UniformCostSearch,
    "Greedy Best-First": GreedyBestFirstSearch,
    "A*": AStarSearch,
}
```

`MAX_MAZE_CELLS` sets a GUI limit on the product of rows and columns. The two
viewport limits cap the displayed Canvas at 800 pixels wide and 600 pixels
high. Scrolling still reaches the full drawing. `CELL_SIZE` gives every
base cell and overlay the same 32-pixel scale. `ANIMATION_DELAY_MS` is the
Normal delay of 20 milliseconds. The speed dictionary also defines Slow
at 150 ms and Fast at 5 ms.

`ALGORITHMS` maps each displayed name to its class. The dictionary's insertion
order supplies the order of the choices in the combobox. Looking up a class
by name gives the Run Search callback a uniform way to call the same timing
wrapper for all five searches.

### Lines 30–34 · Parse an integer entry

```python
def _parse_integer(value: str, error_message: str) -> int:
    try:
        return int(value.strip())
    except ValueError:
        raise ValueError(error_message) from None
```

The helper accepts text and a caller-supplied diagnostic. `strip()` removes
surrounding whitespace before `int()` converts the remaining text. For
example, `" 15 "` becomes 15, and `"3.5"` raises a conversion error.
The `except` block converts that error into the message appropriate to the
field. `from None` suppresses the implicit exception chain in a traceback.
This helper checks conversion. The caller or model checks limits such as
positive dimensions and a maximum cost of at least 2.

### Lines 37–41 · Parse a probability entry

```python
def _parse_probability(value: str, name: str) -> float:
    try:
        return float(value.strip())
    except ValueError:
        raise ValueError(f"{name} must be between 0 and 1.") from None
```

`float()` accepts decimal input after trimming whitespace. When that
conversion raises `ValueError`, the helper reports the named probability
field using an f-string. A value such as `1.1` or `NaN` can convert to a float
successfully. The generator checks the interval from 0 through 1 and
rejects those values there. [Generator validation](../core/generation.md)

### Lines 44–58 · Translate validation diagnostics for the interface

```python
def _validation_message(error: TypeError | ValueError) -> str:
    message = str(error)
    if message == "rows must be positive":
        return "Rows must be a positive integer."
    if message == "cols must be positive":
        return "Columns must be a positive integer."
    for parameter, label in (
        ("wall_probability", "Wall probability"),
        ("weighted_probability", "Weight probability"),
        ("max_cost", "Maximum cost"),
    ):
        if message.startswith(parameter):
            message = label + message[len(parameter):]
            break
    return f"{message.rstrip('.')}."
```

The union annotation covers the two exception types caught by regeneration.
`str(error)` extracts the text. The two exact comparisons turn the model's
dimension messages into the corresponding entry-label wording and return
immediately.

The loop unpacks an internal parameter name and its GUI label. On a prefix
match, the slice `message[len(parameter):]` keeps everything after that name,
so the code replaces only the prefix. `break` ends the loop after one
match. The final return strips existing trailing periods and adds one.
For example, `weighted_probability must be between 0 and 1` becomes
`Weight probability must be between 0 and 1.`. Converted text can now
be assigned to the error label without changing the form or the maze.

### Lines 61–73 · Format a completed search result

```python
def _format_search_result(name: str, result: SearchResult, elapsed: float) -> str:
    statistics = result.statistics
    path_length = statistics.path_length if statistics is not None else None
    path_cost = statistics.path_cost if statistics is not None else None
    return "\n".join((
        f"Algorithm: {name}",
        f"Status: {'Path found' if result.found else 'No path found'}",
        f"Path length: {path_length} moves" if path_length is not None else "Path length: N/A",
        f"Path cost: {path_cost}" if path_cost is not None else "Path cost: N/A",
        f"Nodes discovered: {statistics.nodes_discovered if statistics else 'N/A'}",
        f"Nodes expanded: {statistics.nodes_expanded if statistics else 'N/A'}",
        f"Execution time: {elapsed:.6f} s",
    ))
```

The function accepts a display name, the outcome object, and elapsed
seconds separately. Lines 63–64 use conditional expressions to access the
path metrics only when a statistics record is present. The path rows then
test each metric against `None` so legitimate values of zero are displayed.
A failed search can therefore show unavailable path metrics and still have
discovery and expansion numbers. If statistics are absent entirely, both
counts display `N/A` too.

`result.found` selects the result status text. The `.6f` format rounds the
display to six digits after the decimal point. `"\n".join(...)` joins the
seven strings with line breaks and returns one string for the result label.
No algorithm or renderer is called from this formatter.
[Statistics](../search/statistics.md) · [Timing](../search/timing.md)

### Lines 76–82 · Import Tkinter and create the root window

```python
def launch_window() -> None:
    """Create a maze window for generation and search."""
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Maze Pathfinding")
```

`launch_window()` is the application entry into the GUI. `import tkinter as tk`
gives the library a short local name, and `ttk` supplies themed widgets such
as the combobox. An import of the window module defines functions and constants.
Entering this function is what imports Tkinter and creates the Tk application
root. `root.title()` changes the title shown by the window manager.

A widget is an interface object that can be configured and laid out. Widgets
created with the root as a parent are its children, and the frames below
become parents for groups of related widgets.

### Lines 84–85 · Pack the controls frame into the root

```python
controls = tk.Frame(root)
controls.pack(padx=12, pady=(12, 0))
```

A frame is a container widget. `pack()` places this frame in the root's
layout, using the default top side, with horizontal padding and 12 pixels
above it. The widgets inside the frame will use `grid()` to align labels,
fields, and buttons by row and column. The two layout managers operate in
different parents. The frames are packed into the root, while each frame
grids its own children.

### Lines 87–102 · Create the generation labels and entries

```python
entries = {}
for name, initial, row, column in (
    ("Rows", "15", 0, 0),
    ("Columns", "20", 0, 2),
    ("Wall probability", "0.3", 1, 0),
    ("Weight probability", "0.25", 1, 2),
    ("Maximum cost", "9", 2, 0),
    ("Seed (optional)", "", 2, 2),
):
    tk.Label(controls, text=f"{name}:").grid(
        row=row, column=column, sticky="e", padx=(0, 4), pady=2
    )
    entry = tk.Entry(controls, width=10)
    entry.insert(0, initial)
    entry.grid(row=row, column=column + 1, sticky="w", padx=(0, 12), pady=2)
    entries[name] = entry
```

The loop unpacks each specification into its display name, initial text,
and label position within the controls grid. A `Label` displays the name and
colon, then `grid()` positions it against the east side of the slot. The
`Entry` to its right is an editable one-line field. It is initially empty,
so `insert(0, initial)` fills it at character index zero. Its requested width
is 10 characters. Placing it at `column + 1` and using `sticky="w"` aligns
it against the west side of the adjacent slot. Padding keeps the rows and
the two input groups separated.

The dictionary stores the entry objects by field name. Later, the callback
reads the live text with `.get()` on those objects. The values in this table
are strings, so a blank seed can remain editable and the numeric text does
not need to be parsed until generation.

### Lines 104–107 · Lay out a separate frame for the drawing area

```python
canvas_frame = tk.Frame(root)
canvas_frame.pack(padx=12, pady=12)
canvas_frame.grid_rowconfigure(0, weight=1)
canvas_frame.grid_columnconfigure(0, weight=1)
```

The Canvas area is a second child of the root, packed below the controls.
Within this frame, row 0 and column 0 get weight 1. If the frame has extra
grid space, the weighted row and column can take that space. This prepares
the grid slot that holds the Canvas.

### Lines 109–122 · Place the Canvas and connect both scrollbars

```python
canvas = tk.Canvas(canvas_frame)
canvas.grid(row=0, column=0, sticky="nsew")
vertical_scrollbar = tk.Scrollbar(
    canvas_frame, orient="vertical", command=canvas.yview
)
vertical_scrollbar.grid(row=0, column=1, sticky="ns")
horizontal_scrollbar = tk.Scrollbar(
    canvas_frame, orient="horizontal", command=canvas.xview
)
horizontal_scrollbar.grid(row=1, column=0, sticky="ew")
canvas.configure(
    yscrollcommand=vertical_scrollbar.set,
    xscrollcommand=horizontal_scrollbar.set,
)
```

The Canvas stores and displays all maze drawing items. `sticky="nsew"`
lets it fill its grid slot in all directions. The vertical scrollbar is
to the right and stretches north–south, while the horizontal one is below
and stretches east–west.

The scrollbar `command` values are bound Canvas methods passed without
parentheses. Tk calls them to change the corresponding view as the user
scrolls. In the other direction, the Canvas reports its visible fractions
through `yscrollcommand` and `xscrollcommand` to the scrollbars' `set` methods.
This two-way connection keeps the view and the scrollbar thumbs in sync.
The same Canvas and scrollbars serve each regenerated maze.

### Lines 124–134 · Add the error label and algorithm selector

```python
error_label = tk.Label(controls, text="", fg="#b91c1c")
error_label.grid(row=4, column=0, columnspan=4, sticky="w", pady=(4, 0))

tk.Label(controls, text="Algorithm:").grid(
    row=5, column=0, sticky="e", padx=(0, 4), pady=(8, 0)
)
algorithm_box = ttk.Combobox(
    controls, values=tuple(ALGORITHMS), state="readonly", width=18
)
algorithm_box.set("BFS")
algorithm_box.grid(row=5, column=1, sticky="w", pady=(8, 0))
```

The error label starts empty and uses a red foreground for diagnostics.
`columnspan=4` gives it the width of all four control columns, with its text
aligned to the west. The next row pairs the Algorithm label with a themed
combobox. Iterating over the dictionary with `tuple(ALGORITHMS)` yields
its names in insertion order. `readonly` lets the user select a listed value
without freely typing into the field. `set("BFS")` chooses the default, and
the callback reads the combobox when the user requests a search.

### Lines 135–144 · Add speed selection and result output

```python
tk.Label(controls, text="Animation speed:").grid(
    row=6, column=0, sticky="e", padx=(0, 4), pady=(4, 0)
)
speed_box = ttk.Combobox(
    controls, values=tuple(ANIMATION_SPEEDS), state="readonly", width=18
)
speed_box.set("Normal")
speed_box.grid(row=6, column=1, sticky="w", pady=(4, 0))
result_label = tk.Label(controls, text="", justify="left", anchor="w")
result_label.grid(row=7, column=0, columnspan=4, sticky="w", pady=(8, 0))
```

The speed selector has the same structure as the algorithm selector, with
choices Slow, Normal, and Fast and a default of Normal. Each animation
scheduling call reads its current value. The row also has room for the
playback buttons created later.

The result label starts empty. `justify="left"` aligns the lines of its
multiline text with each other, and `anchor="w"` places that text at the
left edge of the label. A four-column span lets it show playback status,
progress, or a completed search report.

### Lines 146–151 · Initialize the model and shared playback state

```python
current_maze: Maze | None = None
playback_session = 0
pending_callback: str | None = None
playback_state = "idle"
active_search: tuple[str, Maze, SearchResult, float] | None = None
event_index = 0
```

These values are local to `launch_window()` and shared by its nested
callbacks. A callback that reads them can refer to the enclosing names.
To assign a new value to one of those names, it declares it `nonlocal`.

| Variable | Meaning and initial value |
| --- | --- |
| `current_maze` | The latest successfully generated and drawn maze. Starts as `None`. |
| `playback_session` | An integer identifying the current playback session. It starts at 0 and increases whenever playback is canceled. |
| `pending_callback` | The identifier returned by `root.after()` for the one queued event, or `None` when the window has none scheduled. |
| `playback_state` | One of `"idle"`, `"running"`, `"paused"`, or `"completed"`. Initially idle. |
| `active_search` | A tuple of algorithm name, maze reference, result, and elapsed seconds. Starts as `None` and is retained across pause and step operations. |
| `event_index` | The zero-based index of the next event in the active result. It is also the number already processed. Initially 0. |

### Lines 153–165 · Synchronize the playback buttons with the state

```python
def set_playback_state(state: str) -> None:
    nonlocal playback_state
    playback_state = state
    pause_button.configure(
        text="Resume" if state == "paused" else "Pause",
        state="normal" if state in ("running", "paused") else "disabled",
    )
    can_step = (
        state == "paused"
        and active_search is not None
        and event_index < len(active_search[2].events)
    )
    step_button.configure(state="normal" if can_step else "disabled")
```

This nested function rebinds the enclosing `playback_state`. The two
conditional expressions choose the text and enabled state of the pause
button. The button is enabled during running and paused playback and
reads Resume only while paused.

Step Forward is enabled only when playback is paused, an active search
exists, and the index is below the number of events in its result.
`active_search[2]` selects the third tuple item, the `SearchResult`.
`and` short-circuits when a condition fails, so the index lookup is safe
if no result is active. Both buttons are disabled in idle and completed
states. The helper reads the button objects from the closure when it runs.
They are created before the initial generation calls this helper.

### Lines 167–172 · Invalidate and cancel pending playback

```python
def cancel_playback() -> None:
    nonlocal playback_session, pending_callback
    playback_session += 1
    if pending_callback is not None:
        root.after_cancel(pending_callback)
        pending_callback = None
```

The `nonlocal` declaration allows both enclosing values to be rebound.
Incrementing `playback_session` makes all callbacks carrying the previous
number stale. It happens even if there is no pending callback. If an
identifier exists, `root.after_cancel()` removes that scheduled work
from the Tk queue, and assigning `None` makes the pending slot available.

This helper allows each caller to decide what to do with the current
maze, result, index, and overlays. Pause keeps them available. A new search
or a successful generation builds different state after cancellation.

### Lines 174–181 · Schedule one callback for the current session

```python
def schedule_next_event() -> None:
    nonlocal pending_callback
    if playback_state != "running" or pending_callback is not None:
        return
    session = playback_session
    pending_callback = root.after(
        ANIMATION_SPEEDS[speed_box.get()], lambda: play_next_event(session)
    )
```

The guard allows scheduling only while running and with an empty
pending slot. This prevents a second pending callback if scheduling
is requested again before the first one fires. The local `session`
stores the current playback number at scheduling time. The parameterless
`lambda` is the callable Tk will invoke later, and it closes over
that saved number.

`root.after(delay, callback)` queues a one-time callback with a delay
in milliseconds and returns its identifier. The code looks up the current
speed selection at this point. A speed change affects the next callback
scheduled and leaves any already queued delay as it was submitted.
Scheduling hands control back to Tk's event loop between events, so input
can be handled during playback without a blocking animation loop. The
delay is a scheduling request, not a measurement of search execution.

### Lines 183–194 · Finish playback and present the result

```python
def finish_playback() -> None:
    nonlocal active_search
    if active_search is None:
        return
    name, maze, result, elapsed = active_search
    cancel_playback()
    canvas.delete(SEARCH_TAG)
    if result.found:
        draw_solution_path(canvas, maze, result.path, cell_size=CELL_SIZE)
    result_label.configure(text=_format_search_result(name, result, elapsed))
    active_search = None
    set_playback_state("completed")
```

The guard returns immediately if there is no result to finish. Tuple
unpacking gets the algorithm name, the exact maze the search used, its
result, and its elapsed time. Cancellation retires the current session.
`canvas.delete(SEARCH_TAG)` removes only the exploration indicator group.
On success the renderer draws the result's path. On failure the route
stays clear, since Run Search cleared the previous path before playback.

The formatter supplies the final result text for both outcomes. Setting
`active_search` to `None` discards the playback record, then the completed
state disables both playback buttons. The index still records the last
progress count until a successful generation or new search resets it.

### Lines 196–209 · Consume one event and update progress

```python
def advance_one_event() -> None:
    nonlocal event_index
    if active_search is None or event_index >= len(active_search[2].events):
        return
    name, maze, result, _ = active_search
    draw_search_event(canvas, maze, result.events[event_index], cell_size=CELL_SIZE)
    event_index += 1
    if event_index == len(result.events):
        finish_playback()
    elif playback_state == "paused":
        result_label.configure(
            text=f"Algorithm: {name}\nStatus: Paused\n"
                 f"Progress: {event_index} / {len(result.events)} events"
        )
```

The guard handles an absent result or an exhausted index. `or`
short-circuits when `active_search` is `None`, so the tuple is not
indexed in that case. The function unpacks the active tuple, with `_`
marking the unused elapsed value. It passes the event at the current
index to the renderer, then increments `event_index` to point at the
next event.

Equality with the event count means the last event was drawn, so the same
call completes playback. If more events remain and the window is paused,
the adjacent f-strings build a status label with the number processed.
Ordinary running playback leaves the animating status in place between
events. This function never queues a callback itself, so Step Forward
can call it while paused.

### Lines 211–218 · Accept a timer callback only for current running playback

```python
def play_next_event(session: int) -> None:
    nonlocal pending_callback
    if session != playback_session or playback_state != "running":
        return
    pending_callback = None
    advance_one_event()
    if playback_state == "running":
        schedule_next_event()
```

`session` is the number captured when the callback was scheduled. The
guard compares it with the current number and checks the running state.
A stale callback returns before clearing the pending slot. This protects
the new run's pending identifier if an old callback is invoked after
cancellation, and prevents that old callback from advancing the new
event index.

An accepted callback is a one-shot delivery, so clearing `pending_callback`
marks it consumed. The function draws one event, then checks the state
again. If the event completed playback, the state is `"completed"` and
there is no successor. If events remain, scheduling reads the current
speed and queues the next callback.

### Lines 220–232 · Read the dimensions and limit large GUI requests

```python
def regenerate() -> None:
    nonlocal current_maze, active_search, event_index
    try:
        rows = _parse_integer(
            entries["Rows"].get(), "Rows must be a positive integer."
        )
        cols = _parse_integer(
            entries["Columns"].get(), "Columns must be a positive integer."
        )
        if rows > 0 and cols > 0 and rows * cols > MAX_MAZE_CELLS:
            raise ValueError(
                f"Maze is too large. Maximum: {MAX_MAZE_CELLS} cells."
            )
```

This callback can replace the current maze and clear playback state, so it
declares those enclosing names with `nonlocal`. The `try` starts with two
entry reads. `.get()` gives the current text and `_parse_integer()` either
returns a number or raises the specified diagnostic.

For two positive dimensions the product must be at most 2,500. Equality is
accepted, for example 50 rows by 50 columns. The `and` condition uses the
size limit only for positive dimensions. The model constructor later
handles nonpositive dimensions with its own errors. An oversized request
raises before maze generation or any state change.

### Lines 233–246 · Convert the probability, maximum-cost, and seed entries

```python
wall_probability = _parse_probability(
    entries["Wall probability"].get(), "Wall probability"
)
weighted_probability = _parse_probability(
    entries["Weight probability"].get(), "Weight probability"
)
max_cost = _parse_integer(
    entries["Maximum cost"].get(), "Maximum cost must be an integer."
)
seed_text = entries["Seed (optional)"].get().strip()
seed = (
    _parse_integer(seed_text, "Seed must be an integer or left blank.")
    if seed_text else None
)
```

These lines still run inside the `try`. The two probability fields are
parsed as floats, and Maximum cost is parsed as an integer. The generator
checks their permitted values. The weight probability controls how often
an eligible walkable cell receives a cost above 1, and the maximum is the
upper bound for such costs.

The seed entry is stripped before deciding whether to parse it. An empty
or whitespace-only value yields `None`. Nonempty text goes through the
integer parser. For example, `"0"` is nonempty and becomes the seed 0.
An integer seed and the same generation options reproduce the layout and
weights. `None` leaves seeding to the generator.

### Lines 247–257 · Generate locally or report an input error

```python
    maze = generate_maze(
        rows,
        cols,
        wall_probability=wall_probability,
        weighted_probability=weighted_probability,
        max_cost=max_cost,
        seed=seed,
    )
except (TypeError, ValueError) as error:
    error_label.configure(text=_validation_message(error))
    return
```

This is the end of the `try` block. The call passes the dimensions by
position and names each remaining setting. `generate_maze()` applies the
model's validation, protects a start-to-goal route, and samples the walls
and costs. The returned maze is still local to this invocation.
[Generator implementation](../core/generation.md)

The exception tuple catches `TypeError` or `ValueError` from the parsing
and generation steps. The handler updates the error label and returns
before canceling playback or touching the Canvas. As a result, an
invalid edit leaves the user's entry text, displayed maze, scroll position,
current result, and pending or paused playback available. A later click
can try the corrected values.

### Lines 259–272 · Install and display the new maze after success

```python
cancel_playback()
draw_maze(canvas, maze, cell_size=CELL_SIZE)
canvas.configure(
    width=min(maze.cols * CELL_SIZE, MAX_VIEWPORT_WIDTH),
    height=min(maze.rows * CELL_SIZE, MAX_VIEWPORT_HEIGHT),
)
canvas.xview_moveto(0)
canvas.yview_moveto(0)
current_maze = maze
active_search = None
event_index = 0
set_playback_state("idle")
result_label.configure(text="")
error_label.configure(text="")
```

Once generation succeeds, the window invalidates any old callbacks before
drawing. `draw_maze()` clears the Canvas and sets the scroll region to the
new grid dimensions. This callback then caps the requested visible width
and height with `min()`. Because it changes only those two options, the full
scroll region remains available through the scrollbars. The two view calls
reset the horizontal and vertical fractions to zero, returning the view
to the upper-left corner.

The new maze becomes the current model for future runs. The old result
is released, the next event index resets to zero, and the playback state
returns to idle. Both status labels are cleared. The controls, selection
values, Canvas, and scrollbars are reused.

### Lines 274–284 · Validate that a search can be started

```python
def run_search() -> None:
    nonlocal active_search, event_index
    maze = current_maze
    if maze is None:
        error_label.configure(text="Generate a maze before running a search.")
        return
    name = algorithm_box.get()
    algorithm_type = ALGORITHMS.get(name)
    if algorithm_type is None:
        error_label.configure(text="Select a valid algorithm.")
        return
```

The Run Search callback uses the current maze, which may be absent if
initial generation failed. It shows a diagnostic and returns in that
case. Then it reads the combobox value and uses dictionary `.get()` to
find the corresponding class. An unknown name yields `None`, so it also
gets a diagnostic. Both early returns precede cancellation or drawing.
The user starts the selected algorithm by clicking Run Search.

### Lines 286–298 · Run the selected search and begin playback

```python
result, elapsed = measure_search_execution(algorithm_type(), maze)
cancel_playback()
canvas.delete(SEARCH_TAG)
draw_solution_path(canvas, maze, (), cell_size=CELL_SIZE)
active_search = (name, maze, result, elapsed)
event_index = 0
result_label.configure(text=f"Algorithm: {name}\nStatus: Animating exploration...")
error_label.configure(text="")
set_playback_state("running")
if result.events:
    schedule_next_event()
else:
    finish_playback()
```

`algorithm_type()` creates a fresh instance of the selected class.
The timing helper calls its `search(maze)` method once and returns a pair,
which the assignment unpacks. That call runs synchronously in the GUI
handler and produces the full event sequence before animation begins.
The timing covers the search method, including work such as path
reconstruction. Drawing and scheduled playback happen afterward.
[Search execution timing](../search/timing.md)

Only after that call returns does the window cancel any previous playback.
It removes the old exploration outlines by tag and clears the old solution
by sending an empty tuple to the path renderer. The Canvas base drawing and
scroll position stay in place. The new tuple stores the selected name,
maze, result, and elapsed time for the whole playback, even if the user
changes the combobox later. The index resets to zero, the status becomes
Animating exploration, the error is cleared, and the playback state becomes
running.

A nonempty event tuple schedules the first event. An empty tuple skips
scheduling and completes within this callback, so a result with no
exploration events can still display its path and statistics.

### Lines 300–315 · Pause or resume an active search

```python
def toggle_pause() -> None:
    if playback_state == "running" and active_search is not None:
        cancel_playback()
        set_playback_state("paused")
        name, _, result, _ = active_search
        result_label.configure(
            text=f"Algorithm: {name}\nStatus: Paused\n"
                 f"Progress: {event_index} / {len(result.events)} events"
        )
    elif playback_state == "paused" and active_search is not None:
        name = active_search[0]
        set_playback_state("running")
        result_label.configure(
            text=f"Algorithm: {name}\nStatus: Animating exploration..."
        )
        schedule_next_event()
```

The first condition pauses a running search only if an active result
exists. It invalidates and cancels the timer, sets the state and button
labels, and shows progress using the number already processed. The
two `_` targets mark values unused for formatting. The result tuple,
event index, and existing overlays stay in place.

The second branch handles a paused active search. It reads the name from
the stored result tuple, restores the running state, and schedules one
callback using the current speed. Playback continues from the saved
index, and the scheduling guard prevents a duplicate pending callback.
Neither branch runs in idle or completed state.

### Lines 317–323 · Step once while paused and close safely

```python
def step_forward() -> None:
    if playback_state == "paused":
        advance_one_event()

def close_window() -> None:
    cancel_playback()
    root.destroy()
```

`step_forward()` checks the state independently of whether the button
is enabled. It calls the one-event function directly, with no timer.
If events remain, the window stays paused and displays the new progress.
Stepping the last event takes the same completion path as timed playback.

`close_window()` cancels pending work and invalidates the session before
destroying the root and its child widgets. A stale callback delivered
after cancellation would fail the saved-session check before using the
Canvas. Destroying the root closes the window and lets the event loop
return.

### Lines 325–338 · Install the controls and connect their callbacks

```python
tk.Button(controls, text="Generate New Maze", command=regenerate).grid(
    row=3, column=0, columnspan=4, pady=(8, 0)
)
tk.Button(controls, text="Run Search", command=run_search).grid(
    row=5, column=2, columnspan=2, pady=(8, 0)
)
pause_button = tk.Button(
    controls, text="Pause", command=toggle_pause, state="disabled"
)
pause_button.grid(row=6, column=2, pady=(4, 0))
step_button = tk.Button(
    controls, text="Step Forward", command=step_forward, state="disabled"
)
step_button.grid(row=6, column=3, pady=(4, 0))
```

Each `command=` option receives the callback function itself.
Tk calls it when the button is activated.
The generation button spans the four control columns. Run Search is
placed next to the algorithm selector. These two buttons remain
available during playback so a user can replace the current maze or run.

Pause and Step Forward are placed next to the speed selector. Their
widget references are saved so `set_playback_state()` can configure
them later. Both start disabled, because there is no search to pause
or step.

### Lines 339–341 · Register the close protocol, generate, and enter the event loop

```python
root.protocol("WM_DELETE_WINDOW", close_window)
regenerate()
root.mainloop()
```

The window-manager close protocol routes a normal window-close request
to `close_window`. The direct call to `regenerate()` then reads the
default entries and draws the initial maze. All widgets and callbacks
it needs exist by this point.

`mainloop()` enters Tk's event loop. The loop handles input, widget
updates, window-manager messages, and queued `after()` callbacks. Buttons
and timers call the functions registered earlier. Between playback
events the loop can handle other work, including pause, regeneration,
or close requests. When the root is destroyed and the loop returns,
`launch_window()` falls through with its annotated `None` result.

## Execution Examples

### Application startup

1. Both the top-level script and the package entry point call `maze.app.main()`
   when they are executed as `__main__`. That function imports `launch_window`
   locally and calls it. [Script entry point](../../main.py) ·
   [Package entry point](../../maze/__main__.py) · [Application](../../maze/app.py)
2. `launch_window()` imports Tkinter and creates the root, its two frames,
   and the controls. The canvas frame contains the Canvas and both
   scrollbars. The control frame contains entries, selectors, status labels,
   and buttons.
3. The function registers the button callbacks and the window-close
   handler. It calls `regenerate()` with the defaults in the entry
   widgets. This creates a 15-row, 20-column maze with wall probability
   0.3, weight probability 0.25, maximum cost 9, and a blank seed
   interpreted as `None`.
4. `draw_maze()` draws a 640-by-480-pixel grid and sets the scroll region
   to those dimensions. Both dimensions fit under the viewport limits.
   The view starts at fraction zero on both axes, the maze becomes current,
   and playback is idle with both playback buttons disabled.
5. `root.mainloop()` begins dispatching user actions and any later
   scheduled callbacks.

### Generate a new maze

Suppose the rows and columns entries contain `" 20 "` and `"30"`, the other
numeric entries retain their defaults, and the seed entry is `"42"`.
On Generate New Maze, the dimension parser trims and converts the two
strings. The product is 600, below the limit. The callback converts
the probability and cost entries and passes seed 42 to the generator
along with the other values. Because generation succeeds, cancellation
happens before the new grid is drawn.

The new full Canvas scroll region is `(0, 0, 960, 640)`. The visible size
is capped at 800 by 600 pixels. Both view fractions reset to zero, and
the current maze points to the new 20-by-30 model. The result and error
labels become blank, and the window is ready to run a new search.

For a rejected request, consider rows 51 and columns 50. Their product
is 2,550, so the error label displays `Maze is too large. Maximum: 2500 cells.`
before the generator is called. The user can correct the entries while
the previous maze, scroll position, and playback remain available.

### Run BFS and play the recorded events

Take a one-row, three-column maze with all costs 1. The start is `(0, 0)`
and the goal is `(0, 2)`. The algorithm selector is set to BFS and the
speed to Normal. Run Search creates a `BreadthFirstSearch` instance and
times it against the current maze. The search immediately produces the
path `((0, 0), (0, 1), (0, 2))` and the event sequence below. The animation
then begins from index 0 with a 20 ms scheduling delay.

| Event index before drawing | Event | Cell | Effect in playback |
| ---: | --- | --- | --- |
| 0 | `DISCOVERED` | `(0, 0)` | Draws the start's discovery outline. |
| 1 | `EXPANDED` | `(0, 0)` | Replaces the start's indicator with the expansion color. |
| 2 | `DISCOVERED` | `(0, 1)` | Marks discovery of the middle cell. |
| 3 | `EXPANDED` | `(0, 1)` | Updates the middle cell's indicator. |
| 4 | `DISCOVERED` | `(0, 2)` | Marks discovery of the goal. |
| 5 | `GOAL_FOUND` | `(0, 2)` | Updates the goal indicator, then completes playback after the index advances to 6. |

The callback chain schedules one outstanding event at a time. The last
callback passes the goal event to the renderer and then clears the
exploration group in the same callback. The window draws the purple route,
disables both playback buttons, and displays the final statistics.

This headless example uses the real BFS result and a fixed illustrative
duration to show exactly what the formatter returns.

```python
from maze.gui.window import _format_search_result
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch

result = BreadthFirstSearch().search(Maze(1, 3))
assert result.path == ((0, 0), (0, 1), (0, 2))
print(_format_search_result("BFS", result, 0.000431))
```

```text
Algorithm: BFS
Status: Path found
Path length: 2 moves
Path cost: 2
Nodes discovered: 3
Nodes expanded: 2
Execution time: 0.000431 s
```

### Pause, step forward, and resume

Use the same six-event sequence. After two timed callbacks, the start's
expansion is visible and `event_index` is 2. The third event is waiting.

| Action | State and index afterward | Result |
| --- | --- | --- |
| Pause | Paused, index 2 | Advances the session number, cancels the pending timer, shows `Progress: 2 / 6 events`, and enables Step Forward. |
| Step Forward | Paused, index 3 | Draws the middle cell's discovery at index 2, shows `Progress: 3 / 6 events`, and queues no timer. |
| Select Fast | Paused, index 3 | Records the selection in the combobox. The paused result and progress are retained. |
| Resume | Running, index 3 | Disables Step Forward and schedules with the current 5 ms delay. |
| Next timer callback | Running, index 4 | Draws the middle cell's expansion at index 3. Subsequent callbacks continue with the goal's events. |

If a step processes the final event, it immediately runs the completion
handler and displays the final path and statistics.

During running playback a speed change takes effect on the next
scheduling call. For example, selecting Fast while a 20 ms callback is
already queued leaves that callback's 20 ms request in place. Its
successor is scheduled at 5 ms. The stored events, path, and measured
execution time come from the original search.

### Regenerate while playback is running

Suppose a callback is waiting to draw an event from the current result.
When valid input produces a new maze, `cancel_playback()` advances the
session number and cancels the waiting callback before `draw_maze()`
replaces the grid. The new maze becomes current, the active result is
cleared, the index resets to zero, and playback returns to idle.

If a saved copy of that old callback is invoked, its session number
differs from the current value. The guard returns before accessing the
Canvas or clearing a pending identifier. The same guard protects a
replacement search and a window whose close handler just canceled
playback. On invalid regeneration, the error handler returns before
those changes, so the old result can still finish playing or remain
paused.

## Edge Cases

| Situation | Behavior |
| --- | --- |
| Invalid numeric text, out-of-range probability, or maximum cost below 2 | Updates the error label and returns before redraw or cancellation. Float conversion accepts nonfinite strings such as `NaN`, which generation then rejects. |
| Blank seed, including whitespace | Passes `None` to the generator. Signed integers and zero are passed as integer seeds. |
| Positive dimensions multiplying to exactly 2,500 | Passes the GUI size check. A larger product raises a validation error before generation. |
| Run Search before successful generation | Shows the request to generate a maze. It does not schedule playback. |
| Unrecognized algorithm name | Shows the selection error. An already active playback can continue. |
| Starting a new search during running or paused playback | Runs the selected search on the current maze, retires the old playback, clears its overlays, and starts the replacement from event index zero. |
| Unsuccessful result with events | Plays the events, clears exploration at completion, and reports `No path found` with the available counts. |
| Result has no events | Finishes immediately, drawing a path only if the result is successful. |
| Start equals goal | A built-in search reports a one-coordinate path. The formatter displays zero moves and zero cost. |
| Step Forward while running, idle, or completed | The button is disabled, and the callback's state guard also blocks advancement. |
| Close during running or paused playback | Advances the session number, cancels the queued callback if present, and destroys the root. |

## Design Decisions

Generation is staged so that parsing and the generator's model-level
validation finish before the window paints or replaces the current maze.
A user can recover from a typo without losing the currently visible
path, viewport, or progress. The renderer establishes the full scroll
region, and the window bounds only the visible size. Search playback can
then update tagged outlines at the same scroll position.

The selected algorithm completes once and stores its result. Subsequent
animation callbacks consume that fixed sequence and do one draw at a
time. This keeps animation speed separate from search time and lets
ordinary Tk input events run between animation callbacks. The timer
identifier limits pending work to one event. The session number prevents
a retired callback from accessing the current playback state.

### Headless window tests

The tests put fake `tkinter` and `tkinter.ttk` modules in `sys.modules`.
Their mocked constructors return a mock root, a recording Canvas, and
small fake widgets. The entries and comboboxes return test-provided
values, labels keep the latest text, and buttons keep their command and
enabled state. The fake `mainloop()` records the call, so setup can be
tested without a real Tk interpreter or display.
[Fake widgets and setup](../../tests/test_gui_window.py#L35-L163)

The fake scheduler records each delay, callback, and identifier. When a
test advances it, the scheduler removes a pending callback and invokes
its function. Tests can check that a normal tick draws exactly one event,
that Pause cancels the timer, that Step Forward schedules nothing, and
that Resume uses the latest speed. They can also save canceled callbacks
and call them deliberately to verify that the session guard prevents
any stale event from drawing or disturbing a newer pending callback.
[Playback order](../../tests/test_gui_window.py#L1061-L1155) ·
[Cancellation on a new search](../../tests/test_gui_window.py#L1212-L1278) ·
[Step and resume](../../tests/test_gui_window.py#L1817-L1897)

Validation tests inject malformed values, out-of-range probabilities, and
oversized dimensions and inspect the messages and preserved Canvas state.
Other tests use real searches and the real renderer with mock widgets to
check that recorded geometry, labels, and costs agree across modules.
These tests check the state transitions and call ordering deterministically,
without relying on screen output or timer delays.
[Input validation tests](../../tests/test_gui_window.py#L441-L499) ·
[Renderer integration test](../../tests/test_gui_window.py#L2332-L2409)

## Key Takeaways

The window validates new generation settings before replacing the maze.
It times one complete search and then uses Tk callbacks to display the
recorded events. Pause and Step Forward preserve the next event index,
while the pending timer and session number keep canceled playback from
affecting a new maze, a new search, or a closed window.
