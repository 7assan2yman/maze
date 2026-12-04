import unittest

from maze.cell import Cell
from maze.maze import Maze


class TestMaze(unittest.TestCase):
    def test_maze_can_be_created_with_valid_dimensions(self) -> None:
        maze = Maze(3, 4)

        self.assertIsInstance(maze.grid, list)

    def test_maze_stores_row_count(self) -> None:
        self.assertEqual(Maze(3, 4).rows, 3)

    def test_maze_stores_column_count(self) -> None:
        self.assertEqual(Maze(3, 4).cols, 4)

    def test_grid_has_requested_number_of_rows(self) -> None:
        self.assertEqual(len(Maze(3, 4).grid), 3)

    def test_each_row_has_requested_number_of_cells(self) -> None:
        maze = Maze(3, 4)

        for row in maze.grid:
            self.assertEqual(len(row), 4)

    def test_every_grid_element_is_a_cell(self) -> None:
        maze = Maze(3, 4)

        for row in maze.grid:
            for cell in row:
                self.assertIsInstance(cell, Cell)

    def test_every_cell_is_initially_walkable(self) -> None:
        maze = Maze(3, 4)

        for row in maze.grid:
            for cell in row:
                self.assertFalse(cell.is_wall)

    def test_every_cell_initially_has_unit_cost(self) -> None:
        maze = Maze(3, 4)

        for row in maze.grid:
            for cell in row:
                self.assertEqual(cell.cost, 1)

    def test_get_cell_returns_cell_at_row_and_column(self) -> None:
        maze = Maze(3, 4)

        self.assertIs(maze.get_cell((1, 2)), maze.grid[1][2])
        self.assertIsNot(maze.get_cell((1, 2)), maze.grid[2][1])

    def test_rows_are_independent_lists(self) -> None:
        maze = Maze(3, 4)

        self.assertEqual(len({id(row) for row in maze.grid}), 3)

    def test_separate_mazes_have_independent_grids(self) -> None:
        first = Maze(2, 2)
        second = Maze(2, 2)

        self.assertIsNot(first.grid, second.grid)
        self.assertIsNot(first.grid[0], second.grid[0])
        self.assertIsNot(first.get_cell((0, 0)), second.get_cell((0, 0)))

    def test_square_and_rectangular_mazes_are_supported(self) -> None:
        for rows, cols in ((2, 2), (2, 3), (3, 2)):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                self.assertEqual(len(maze.grid), rows)
                self.assertTrue(all(len(row) == cols for row in maze.grid))

    def test_one_by_one_maze_can_be_constructed(self) -> None:
        maze = Maze(1, 1)

        self.assertEqual(len(maze.grid), 1)
        self.assertEqual(len(maze.grid[0]), 1)
        self.assertIsInstance(maze.get_cell((0, 0)), Cell)

    def test_zero_dimensions_are_rejected(self) -> None:
        for rows, cols, name in ((0, 5, "rows"), (5, 0, "cols")):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(ValueError, f"^{name} must be positive$"):
                    Maze(rows, cols)

    def test_negative_dimensions_are_rejected(self) -> None:
        for rows, cols, name in ((-1, 5, "rows"), (5, -3, "cols")):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(ValueError, f"^{name} must be positive$"):
                    Maze(rows, cols)

    def test_float_dimensions_are_rejected(self) -> None:
        for rows, cols, name in ((5.0, 5, "rows"), (5, 5.0, "cols")):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(TypeError, f"^{name} must be an integer$"):
                    Maze(rows, cols)

    def test_string_dimensions_are_rejected(self) -> None:
        for rows, cols, name in (("5", 5, "rows"), (5, "5", "cols")):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(TypeError, f"^{name} must be an integer$"):
                    Maze(rows, cols)

    def test_boolean_dimensions_are_rejected(self) -> None:
        for rows, cols, name in (
            (True, 5, "rows"),
            (False, 5, "rows"),
            (5, True, "cols"),
            (5, False, "cols"),
        ):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(TypeError, f"^{name} must be an integer$"):
                    Maze(rows, cols)

    def test_none_dimensions_are_rejected(self) -> None:
        for rows, cols, name in ((None, 5, "rows"), (5, None, "cols")):
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaisesRegex(TypeError, f"^{name} must be an integer$"):
                    Maze(rows, cols)
