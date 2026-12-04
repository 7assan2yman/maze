"""Calculate movement costs for maze paths."""

from maze.coordinates import Coordinate
from maze.maze import Maze


def calculate_path_cost(maze: Maze, path: tuple[Coordinate, ...]) -> int:
    """Sum legal move costs without charging for the initial position."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze instance")
    if not isinstance(path, tuple):
        raise TypeError("path must be a tuple")
    if not path:
        raise ValueError("path must be nonempty")

    total = 0
    previous: Coordinate | None = None
    for position in path:
        if maze.get_cell(position).is_wall:
            raise ValueError(f"path cannot contain a wall at {position}")
        if previous is not None:
            total += maze.get_movement_cost(previous, position)
        previous = position

    return total
