"""Draw maze cells, search events, and solution paths on a Canvas."""

from __future__ import annotations

from typing import TYPE_CHECKING

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType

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
PATH_COLOR = "#8b5cf6"
PATH_TAG = "solution-path"
DISCOVERED_COLOR = "#0891b2"
EXPANDED_COLOR = "#ea580c"
GOAL_FOUND_COLOR = "#16a34a"
SEARCH_TAG = "search-exploration"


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

    if path:
        try:
            calculate_path_cost(maze, path)
        except IndexError:
            raise ValueError("path is outside the maze") from None
        if path[0] != maze.start or path[-1] != maze.goal:
            raise ValueError("path must run from start to goal")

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

    row, col = event.position
    try:
        cell = maze.get_cell(event.position)
    except IndexError:
        raise ValueError("event is outside the maze") from None
    if cell.is_wall:
        raise ValueError("event cannot mark a wall")
    if event.event_type == SearchEventType.GOAL_FOUND and event.position != maze.goal:
        raise ValueError("goal event must mark the goal")

    color = {
        SearchEventType.DISCOVERED: DISCOVERED_COLOR,
        SearchEventType.EXPANDED: EXPANDED_COLOR,
        SearchEventType.GOAL_FOUND: GOAL_FOUND_COLOR,
    }[event.event_type]
    cell_tag = f"search-cell-{row}-{col}"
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
