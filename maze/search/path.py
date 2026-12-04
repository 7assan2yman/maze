"""Reconstruct paths from search parent mappings."""

from maze.coordinates import Coordinate


def _validate_coordinate(position: object, name: str) -> None:
    if not isinstance(position, tuple) or len(position) != 2:
        raise TypeError(f"{name} must be a tuple of two integers")
    if any(
        isinstance(index, bool) or not isinstance(index, int)
        for index in position
    ):
        raise TypeError(f"{name} must be a tuple of two integers")


def reconstruct_path(
    parents: dict[Coordinate, Coordinate | None],
    start: Coordinate,
    goal: Coordinate,
) -> tuple[Coordinate, ...]:
    """Follow parent references from goal to start and return the ordered path."""
    if not isinstance(parents, dict):
        raise TypeError("parents must be a dictionary")
    _validate_coordinate(start, "start")
    _validate_coordinate(goal, "goal")
    if start not in parents or parents[start] is not None:
        raise ValueError("start must be present with no parent")
    if goal not in parents:
        return ()

    path: list[Coordinate] = []
    visited: set[Coordinate] = set()
    current = goal
    while current != start:
        if current in visited:
            raise ValueError("parent chain contains a cycle")
        visited.add(current)
        path.append(current)

        if current not in parents:
            raise ValueError("parent chain contains a missing coordinate")
        parent = parents[current]
        if parent is None:
            raise ValueError("parent chain ends before reaching start")
        _validate_coordinate(parent, "parent")
        current = parent

    path.append(start)
    path.reverse()
    return tuple(path)
