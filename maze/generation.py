"""Solvable random maze generation."""

from random import Random

from maze.coordinates import Coordinate
from maze.maze import Maze


def generate_maze(
    rows: int,
    cols: int,
    *,
    wall_probability: float = 0.3,
    seed: int | None = None,
) -> Maze:
    """Generate a reproducible random maze with a guaranteed solution.

    Each cell outside a protected start-to-goal path has the given probability
    of becoming a wall. The overall wall fraction can therefore be lower.
    """
    maze = Maze(rows, cols)
    if isinstance(wall_probability, bool) or not isinstance(
        wall_probability, (int, float)
    ):
        raise TypeError("wall_probability must be an integer or float")
    if not 0.0 <= wall_probability <= 1.0:
        raise ValueError("wall_probability must be between 0 and 1")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an integer or None")

    rng = Random(seed)
    stack: list[Coordinate] = [maze.start]
    visited = {maze.start}

    while stack[-1] != maze.goal:
        current = stack[-1]
        unvisited = [
            neighbor for neighbor in maze.get_neighbors(current)
            if neighbor not in visited
        ]
        if unvisited:
            neighbor = rng.choice(unvisited)
            visited.add(neighbor)
            stack.append(neighbor)
        else:
            stack.pop()

    protected = set(stack)
    for row in range(rows):
        for col in range(cols):
            position = (row, col)
            if position not in protected and rng.random() < wall_probability:
                maze.set_wall(position)

    return maze
