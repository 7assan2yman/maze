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


def _parse_integer(value: str, error_message: str) -> int:
    try:
        return int(value.strip())
    except ValueError:
        raise ValueError(error_message) from None


def _parse_probability(value: str, name: str) -> float:
    try:
        return float(value.strip())
    except ValueError:
        raise ValueError(f"{name} must be between 0 and 1.") from None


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


def launch_window() -> None:
    """Create a maze window for generation and search."""
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Maze Pathfinding")

    controls = tk.Frame(root)
    controls.pack(padx=12, pady=(12, 0))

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

    canvas_frame = tk.Frame(root)
    canvas_frame.pack(padx=12, pady=12)
    canvas_frame.grid_rowconfigure(0, weight=1)
    canvas_frame.grid_columnconfigure(0, weight=1)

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
    tk.Label(controls, text="Animation speed:").grid(
        row=6, column=0, sticky="e", padx=(0, 4), pady=(4, 0)
    )
    speed_box = ttk.Combobox(
        controls, values=tuple(ANIMATION_SPEEDS), state="readonly", width=18
    )
    speed_box.set("Normal")
    speed_box.grid(row=6, column=1, sticky="w", pady=(4, 0))
    result_label = tk.Label(controls, text="", justify="left", anchor="w")
    result_label.grid(row=8, column=0, columnspan=4, sticky="w", pady=(8, 0))

    current_maze: Maze | None = None
    playback_session = 0
    pending_callback: str | None = None
    playback_state = "idle"
    last_search: tuple[str, Maze, SearchResult, float] | None = None
    event_index = 0

    def set_playback_state(state: str) -> None:
        nonlocal playback_state
        playback_state = state
        pause_button.configure(
            text="Resume" if state == "paused" else "Pause",
            state="normal" if state in ("running", "paused") else "disabled",
        )
        can_step = (
            state == "paused"
            and last_search is not None
            and event_index < len(last_search[2].events)
        )
        step_button.configure(state="normal" if can_step else "disabled")
        replay_button.configure(state="normal" if last_search else "disabled")

    def cancel_playback() -> None:
        nonlocal playback_session, pending_callback
        playback_session += 1
        if pending_callback is not None:
            root.after_cancel(pending_callback)
            pending_callback = None

    def schedule_next_event() -> None:
        nonlocal pending_callback
        if playback_state != "running" or pending_callback is not None:
            return
        session = playback_session
        pending_callback = root.after(
            ANIMATION_SPEEDS[speed_box.get()], lambda: play_next_event(session)
        )

    def finish_playback() -> None:
        if last_search is None:
            return
        name, maze, result, elapsed = last_search
        cancel_playback()
        canvas.delete(SEARCH_TAG)
        if result.found:
            draw_solution_path(canvas, maze, result.path, cell_size=CELL_SIZE)
        result_label.configure(text=_format_search_result(name, result, elapsed))
        set_playback_state("completed")

    def advance_one_event() -> None:
        nonlocal event_index
        if last_search is None or event_index >= len(last_search[2].events):
            return
        name, maze, result, _ = last_search
        draw_search_event(canvas, maze, result.events[event_index], cell_size=CELL_SIZE)
        event_index += 1
        if event_index == len(result.events):
            finish_playback()
        elif playback_state == "paused":
            result_label.configure(
                text=f"Algorithm: {name}\nStatus: Paused\n"
                     f"Progress: {event_index} / {len(result.events)} events"
            )

    def play_next_event(session: int) -> None:
        nonlocal pending_callback
        if session != playback_session or playback_state != "running":
            return
        pending_callback = None
        advance_one_event()
        if playback_state == "running":
            schedule_next_event()

    def start_playback() -> None:
        nonlocal event_index
        if last_search is None:
            return
        name, maze, result, _ = last_search
        cancel_playback()
        canvas.delete(SEARCH_TAG)
        draw_solution_path(canvas, maze, (), cell_size=CELL_SIZE)
        event_index = 0
        result_label.configure(text=f"Algorithm: {name}\nStatus: Animating exploration...")
        error_label.configure(text="")
        set_playback_state("running")
        if result.events:
            schedule_next_event()
        else:
            finish_playback()

    def regenerate() -> None:
        nonlocal current_maze, last_search, event_index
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

        cancel_playback()
        draw_maze(canvas, maze, cell_size=CELL_SIZE)
        canvas.configure(
            width=min(maze.cols * CELL_SIZE, MAX_VIEWPORT_WIDTH),
            height=min(maze.rows * CELL_SIZE, MAX_VIEWPORT_HEIGHT),
        )
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)
        current_maze = maze
        last_search = None
        event_index = 0
        set_playback_state("idle")
        result_label.configure(text="")
        error_label.configure(text="")

    def run_search() -> None:
        nonlocal last_search
        maze = current_maze
        if maze is None:
            error_label.configure(text="Generate a maze before running a search.")
            return
        name = algorithm_box.get()
        algorithm_type = ALGORITHMS.get(name)
        if algorithm_type is None:
            error_label.configure(text="Select a valid algorithm.")
            return

        result, elapsed = measure_search_execution(algorithm_type(), maze)
        last_search = (name, maze, result, elapsed)
        start_playback()

    def toggle_pause() -> None:
        if playback_state == "running" and last_search is not None:
            cancel_playback()
            set_playback_state("paused")
            name, _, result, _ = last_search
            result_label.configure(
                text=f"Algorithm: {name}\nStatus: Paused\n"
                     f"Progress: {event_index} / {len(result.events)} events"
            )
        elif playback_state == "paused" and last_search is not None:
            name = last_search[0]
            set_playback_state("running")
            result_label.configure(
                text=f"Algorithm: {name}\nStatus: Animating exploration..."
            )
            schedule_next_event()

    def step_forward() -> None:
        if playback_state == "paused":
            advance_one_event()

    def replay() -> None:
        if last_search is not None:
            start_playback()

    def close_window() -> None:
        cancel_playback()
        root.destroy()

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
    replay_button = tk.Button(
        controls, text="Replay", command=replay, state="disabled"
    )
    replay_button.grid(row=7, column=2, columnspan=2, pady=(4, 0))
    root.protocol("WM_DELETE_WINDOW", close_window)
    regenerate()
    root.mainloop()
