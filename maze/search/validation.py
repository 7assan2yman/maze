"""Pre-search validation for maze endpoints."""

from maze.maze import Maze


def validate_search_endpoints(maze: Maze) -> None:
    """Require valid, walkable start and goal cells."""
    if not isinstance(maze, Maze):
        raise TypeError("maze must be a Maze instance")

    for name, position in (("start", maze.start), ("goal", maze.goal)):
        if maze.get_cell(position).is_wall:
            raise ValueError(f"{name} position cannot be a wall")
