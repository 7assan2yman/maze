"""Solvable random maze generation."""

from random import Random

from maze.coordinates import Coordinate
from maze.maze import Maze


def _validate_probability(value: float, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be an integer or float")
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")


def generate_maze(
    rows: int,
    cols: int,
    *,
    wall_probability: float = 0.3,
    weighted_probability: float = 0.0,
    max_cost: int = 9,
    seed: int | None = None,
) -> Maze:
    """Generate a reproducible, solvable maze with optional weights.

    Each cell outside a protected start-to-goal path has the given probability
    of becoming a wall. The overall wall fraction can therefore be lower.
    Each walkable cell other than the start is eligible for random weighting.
    """
    maze = Maze(rows, cols)
    _validate_probability(wall_probability, "wall_probability")
    _validate_probability(weighted_probability, "weighted_probability")
    if isinstance(max_cost, bool) or not isinstance(max_cost, int):
        raise TypeError("max_cost must be an integer")
    if max_cost < 2:
        raise ValueError("max_cost must be at least 2")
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

    if weighted_probability > 0.0:
        for row in range(rows):
            for col in range(cols):
                position = (row, col)
                if position == maze.start or maze.get_cell(position).is_wall:
                    continue
                if rng.random() < weighted_probability:
                    maze.set_cost(position, rng.randint(2, max_cost))

    return maze
