"""Draw a maze's current state on a Tkinter Canvas."""

from __future__ import annotations

from typing import TYPE_CHECKING

from maze.maze import Maze

if TYPE_CHECKING:
    from tkinter import Canvas


NORMAL_COLOR = "#ffffff"
WALL_COLOR = "#374151"
WEIGHTED_COLOR = "#fbbf24"
START_COLOR = "#2563eb"
GOAL_COLOR = "#15803d"
GRID_COLOR = "#9ca3af"
TEXT_COLOR = "#111827"
ENDPOINT_TEXT_COLOR = "#ffffff"


def draw_maze(canvas: Canvas, maze: Maze, *, cell_size: int = 32) -> None:
    """Draw the current maze state on a Tkinter Canvas."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze")
    if isinstance(cell_size, bool) or not isinstance(cell_size, int):
        raise TypeError("cell_size must be an integer")
    if cell_size <= 0:
        raise ValueError("cell_size must be positive")

    width = maze.cols * cell_size
    height = maze.rows * cell_size
    canvas.delete("all")
    canvas.configure(width=width, height=height, scrollregion=(0, 0, width, height))

    for row in range(maze.rows):
        for col in range(maze.cols):
            position = (row, col)
            cell = maze.get_cell(position)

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

            x0 = col * cell_size
            y0 = row * cell_size
            x1 = x0 + cell_size
            y1 = y0 + cell_size
            canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=GRID_COLOR)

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
