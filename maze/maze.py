"""Two-dimensional maze grid."""

import json
from dataclasses import replace

from maze.cell import Cell
from maze.coordinates import Coordinate, DIRECTIONS


MazeSnapshot = tuple[tuple[Cell, ...], ...]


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
        self._start: Coordinate = (0, 0)
        self._goal: Coordinate = (rows - 1, cols - 1)

    @property
    def start(self) -> Coordinate:
        return self._start

    @property
    def goal(self) -> Coordinate:
        return self._goal

    def set_endpoints(self, start: Coordinate, goal: Coordinate) -> None:
        self._validate_position(start)
        self._validate_position(goal)
        if any(self.grid[row][column].is_wall for row, column in (start, goal)):
            raise ValueError("start and goal positions must be walkable")

        self._start = start
        self._goal = goal

    def _validate_position(self, position: Coordinate) -> None:
        if not isinstance(position, tuple) or len(position) != 2:
            raise TypeError("position must be a tuple of two integers")

        row, column = position
        if (
            isinstance(row, bool)
            or not isinstance(row, int)
            or isinstance(column, bool)
            or not isinstance(column, int)
        ):
            raise TypeError("position must be a tuple of two integers")

        if not (0 <= row < self.rows and 0 <= column < self.cols):
            raise IndexError(f"position {position} is outside the maze boundaries")

    def get_cell(self, position: Coordinate) -> Cell:
        self._validate_position(position)
        row, column = position
        return self.grid[row][column]

    def set_wall(self, position: Coordinate, is_wall: bool = True) -> None:
        cell = self.get_cell(position)
        if is_wall is True and position in (self.start, self.goal):
            raise ValueError("Cannot place a wall at the start or goal position")

        row, column = position
        if cell.is_wall is is_wall:
            return

        self.grid[row][column] = replace(cell, is_wall=is_wall)

    def set_cost(self, position: Coordinate, cost: int) -> None:
        cell = self.get_cell(position)
        row, column = position
        self.grid[row][column] = replace(cell, cost=cost)

    def get_neighbors(self, position: Coordinate) -> list[Coordinate]:
        self._validate_position(position)
        row, column = position
        if self.grid[row][column].is_wall:
            return []

        neighbors: list[Coordinate] = []
        for row_offset, column_offset in DIRECTIONS:
            neighbor_row = row + row_offset
            neighbor_column = column + column_offset
            if (
                0 <= neighbor_row < self.rows
                and 0 <= neighbor_column < self.cols
                and not self.grid[neighbor_row][neighbor_column].is_wall
            ):
                neighbors.append((neighbor_row, neighbor_column))
        return neighbors

    def move(
        self,
        position: Coordinate,
        direction: Coordinate,
    ) -> Coordinate | None:
        neighbors = self.get_neighbors(position)
        if not isinstance(direction, tuple) or len(direction) != 2:
            raise TypeError("direction must be a tuple of two integers")

        row_offset, column_offset = direction
        if (
            isinstance(row_offset, bool)
            or not isinstance(row_offset, int)
            or isinstance(column_offset, bool)
            or not isinstance(column_offset, int)
        ):
            raise TypeError("direction must be a tuple of two integers")
        if direction not in DIRECTIONS:
            raise ValueError("direction must be one of the four cardinal offsets")

        row, column = position
        destination = (row + row_offset, column + column_offset)
        return destination if destination in neighbors else None

    def get_movement_cost(
        self,
        source: Coordinate,
        destination: Coordinate,
    ) -> int:
        self._validate_position(source)
        self._validate_position(destination)
        if destination not in self.get_neighbors(source):
            raise ValueError("destination is not a valid neighbor of source")
        return self.get_cell(destination).cost

    def reset(self) -> None:
        self.grid = [
            [Cell() for _ in range(self.cols)] for _ in range(self.rows)
        ]

    def snapshot(self) -> MazeSnapshot:
        return tuple(tuple(row) for row in self.grid)

    def restore_snapshot(self, snapshot: MazeSnapshot) -> None:
        if not isinstance(snapshot, tuple):
            raise TypeError("snapshot must be a tuple of rows")
        if len(snapshot) != self.rows:
            raise ValueError(f"snapshot must contain {self.rows} rows")

        for row in snapshot:
            if not isinstance(row, tuple):
                raise TypeError("snapshot rows must be tuples")
            if len(row) != self.cols:
                raise ValueError(f"snapshot rows must contain {self.cols} cells")
            if any(not isinstance(cell, Cell) for cell in row):
                raise TypeError("snapshot cells must be Cell instances")

        if any(
            snapshot[row][column].is_wall
            for row, column in (self.start, self.goal)
        ):
            raise ValueError("snapshot cannot place a wall at the start or goal")

        self.grid = [list(row) for row in snapshot]

    def to_json(self) -> str:
        data = {
            "rows": self.rows,
            "cols": self.cols,
            "start": list(self.start),
            "goal": list(self.goal),
            "grid": [
                [{"is_wall": cell.is_wall, "cost": cell.cost} for cell in row]
                for row in self.grid
            ],
        }
        return json.dumps(data, sort_keys=True)

    @classmethod
    def from_json(cls, json_string: str) -> "Maze":
        if not isinstance(json_string, str):
            raise TypeError("json_string must be a string")

        data = json.loads(json_string)
        if not isinstance(data, dict):
            raise TypeError("maze JSON must be an object")
        if data.keys() != {"rows", "cols", "start", "goal", "grid"}:
            raise ValueError("maze JSON must contain rows, cols, start, goal, and grid")

        maze = cls(data["rows"], data["cols"])

        endpoints: dict[str, Coordinate] = {}
        for name in ("start", "goal"):
            value = data[name]
            if not isinstance(value, list):
                raise TypeError(f"{name} must be an array of two integers")
            position = tuple(value)
            try:
                maze._validate_position(position)
            except TypeError as exc:
                raise TypeError(f"{name} must be an array of two integers") from exc
            except IndexError as exc:
                raise ValueError(
                    f"{name} {position} is outside maze boundaries"
                ) from exc
            endpoints[name] = position

        grid_data = data["grid"]
        if not isinstance(grid_data, list):
            raise TypeError("grid must be an array of rows")
        if len(grid_data) != maze.rows:
            raise ValueError(f"grid must contain {maze.rows} rows")

        grid: list[list[Cell]] = []
        for row_data in grid_data:
            if not isinstance(row_data, list):
                raise TypeError("grid rows must be arrays")
            if len(row_data) != maze.cols:
                raise ValueError(f"grid rows must contain {maze.cols} cells")

            row: list[Cell] = []
            for cell_data in row_data:
                if not isinstance(cell_data, dict):
                    raise TypeError("grid cells must be objects")
                if cell_data.keys() != {"is_wall", "cost"}:
                    raise ValueError("grid cells must contain is_wall and cost")
                row.append(Cell(is_wall=cell_data["is_wall"], cost=cell_data["cost"]))
            grid.append(row)

        maze.grid = grid
        maze.set_endpoints(endpoints["start"], endpoints["goal"])
        return maze
