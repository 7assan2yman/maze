"""Two-dimensional maze grid."""

from dataclasses import replace

from maze.cell import Cell
from maze.coordinates import Coordinate


class Maze:
    """A grid of initially walkable cells."""

    def __init__(self, rows: int, cols: int) -> None:
        for name, value in (("rows", rows), ("cols", cols)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")
            if value <= 0:
                raise ValueError(f"{name} must be positive")

        self.rows = rows
        self.cols = cols
        self.grid: list[list[Cell]] = [
            [Cell() for _ in range(cols)] for _ in range(rows)
        ]
        self.start: Coordinate = (0, 0)
        self.goal: Coordinate = (rows - 1, cols - 1)

    def get_cell(self, position: Coordinate) -> Cell:
        row, column = position
        return self.grid[row][column]

    def set_wall(self, position: Coordinate, is_wall: bool = True) -> None:
        if is_wall is True and position in (self.start, self.goal):
            raise ValueError("Cannot place a wall at the start or goal position")

        row, column = position
        cell = self.grid[row][column]
        if cell.is_wall is is_wall:
            return

        self.grid[row][column] = replace(cell, is_wall=is_wall)

    def set_cost(self, position: Coordinate, cost: int) -> None:
        row, column = position
        cell = self.grid[row][column]
        self.grid[row][column] = replace(cell, cost=cost)
