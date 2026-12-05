"""Launch the basic Tkinter maze viewer."""

from maze.generation import generate_maze
from maze.gui.renderer import draw_maze


def launch_window() -> None:
    """Create and display a randomly generated maze window."""
    import tkinter as tk

    maze = generate_maze(
        15,
        20,
        wall_probability=0.3,
        weighted_probability=0.25,
        max_cost=9,
    )

    root = tk.Tk()
    root.title("Maze Pathfinding")

    canvas = tk.Canvas(root)
    canvas.pack(padx=12, pady=12)
    draw_maze(canvas, maze)

    root.mainloop()
