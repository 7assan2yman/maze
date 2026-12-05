"""Launch the Tkinter maze viewer with regeneration controls."""

from maze.generation import generate_maze
from maze.gui.renderer import draw_maze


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

    canvas = tk.Canvas(root)
    canvas.pack(padx=12, pady=12)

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

        draw_maze(canvas, maze)
        error_label.configure(text="")

    tk.Button(controls, text="Generate New Maze", command=regenerate).grid(
        row=3, column=0, columnspan=4, pady=(8, 0)
    )
    regenerate()
    root.mainloop()
