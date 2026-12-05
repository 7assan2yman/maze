"""Launch the Tkinter maze viewer with regeneration controls."""

from maze.generation import generate_maze
from maze.gui.renderer import draw_maze


MAX_MAZE_CELLS = 2500
MAX_VIEWPORT_WIDTH = 800
MAX_VIEWPORT_HEIGHT = 600
CELL_SIZE = 32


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


def launch_window() -> None:
    """Create a maze window and let users generate new layouts."""
    import tkinter as tk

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

    def regenerate() -> None:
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

        draw_maze(canvas, maze, cell_size=CELL_SIZE)
        canvas.configure(
            width=min(maze.cols * CELL_SIZE, MAX_VIEWPORT_WIDTH),
            height=min(maze.rows * CELL_SIZE, MAX_VIEWPORT_HEIGHT),
        )
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)
        error_label.configure(text="")

    tk.Button(controls, text="Generate New Maze", command=regenerate).grid(
        row=3, column=0, columnspan=4, pady=(8, 0)
    )
    regenerate()
    root.mainloop()
