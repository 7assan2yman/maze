"""Two-dimensional maze grid."""

from maze.cell import Cell
from maze.coordinates import Coordinate


class Maze:
    """A grid of initially walkable cells."""

    def __init__(self, rows: int, cols: int) -> None:
        self.rows = rows
        self.cols = cols
        self.grid: list[list[Cell]] = [
            [Cell() for _ in range(cols)] for _ in range(rows)
        ]

    def get_cell(self, position: Coordinate) -> Cell:
        row, column = position
        return self.grid[row][column]
