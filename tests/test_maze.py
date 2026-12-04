import json
import unittest
from dataclasses import FrozenInstanceError

from maze.cell import Cell
from maze.maze import Maze, MazeSnapshot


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

    def test_start_defaults_to_top_left(self) -> None:
        self.assertEqual(Maze(5, 7).start, (0, 0))

    def test_goal_defaults_to_bottom_right(self) -> None:
        self.assertEqual(Maze(5, 7).goal, (4, 6))

    def test_endpoints_are_integer_coordinate_tuples(self) -> None:
        maze = Maze(5, 7)

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                self.assertIs(type(position), tuple)
                self.assertEqual(len(position), 2)
                self.assertTrue(all(type(index) is int for index in position))

    def test_endpoints_follow_row_column_order(self) -> None:
        maze = Maze(5, 7)
        goal_row, goal_column = maze.goal

        self.assertEqual(goal_row, maze.rows - 1)
        self.assertEqual(goal_column, maze.cols - 1)

    def test_endpoints_are_within_grid_bounds(self) -> None:
        for rows, cols in ((1, 1), (1, 5), (5, 1), (5, 7)):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                for row, column in (maze.start, maze.goal):
                    self.assertTrue(0 <= row < rows)
                    self.assertTrue(0 <= column < cols)

    def test_endpoint_cells_are_initially_walkable(self) -> None:
        maze = Maze(5, 7)

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                self.assertFalse(maze.get_cell(position).is_wall)
                self.assertEqual(maze.get_cell(position).cost, 1)

    def test_single_cell_maze_has_identical_endpoints(self) -> None:
        maze = Maze(1, 1)

        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (0, 0))

    def test_single_row_maze_endpoints(self) -> None:
        maze = Maze(1, 5)

        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (0, 4))

    def test_single_column_maze_endpoints(self) -> None:
        maze = Maze(5, 1)

        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (4, 0))

    def test_square_and_rectangular_maze_endpoints(self) -> None:
        for rows, cols in ((3, 3), (3, 5), (5, 3)):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                self.assertEqual(maze.start, (0, 0))
                self.assertEqual(maze.goal, (rows - 1, cols - 1))

    def test_separate_mazes_calculate_endpoints_independently(self) -> None:
        first = Maze(2, 3)
        second = Maze(5, 7)

        self.assertEqual(first.start, (0, 0))
        self.assertEqual(first.goal, (1, 2))
        self.assertEqual(second.start, (0, 0))
        self.assertEqual(second.goal, (4, 6))

    def test_endpoint_properties_reject_direct_assignment(self) -> None:
        maze = Maze(3, 3)

        with self.assertRaises(AttributeError):
            maze.start = (1, 0)
        with self.assertRaises(AttributeError):
            maze.goal = (1, 2)

        self.assertEqual((maze.start, maze.goal), ((0, 0), (2, 2)))

    def test_set_endpoints_relocates_both_positions(self) -> None:
        maze = Maze(3, 3)

        result = maze.set_endpoints((0, 1), (2, 1))

        self.assertIsNone(result)
        self.assertEqual((maze.start, maze.goal), ((0, 1), (2, 1)))
        self.assertFalse(maze.get_cell(maze.start).is_wall)
        self.assertFalse(maze.get_cell(maze.goal).is_wall)

    def test_set_endpoints_accepts_weighted_cells_without_changing_grid(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((0, 1), 5)
        maze.set_cost((2, 1), 7)
        before = maze.snapshot()

        maze.set_endpoints((0, 1), (2, 1))

        self.assertEqual(maze.snapshot(), before)
        self.assertEqual(maze.get_cell(maze.start).cost, 5)
        self.assertEqual(maze.get_cell(maze.goal).cost, 7)

    def test_set_endpoints_rejects_walls_without_changing_either_endpoint(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        original_endpoints = (maze.start, maze.goal)
        original_grid = maze.grid

        for start, goal in (((1, 1), (2, 1)), ((0, 1), (1, 1))):
            with self.subTest(start=start, goal=goal):
                with self.assertRaises(ValueError):
                    maze.set_endpoints(start, goal)
                self.assertEqual((maze.start, maze.goal), original_endpoints)
                self.assertIs(maze.grid, original_grid)

    def test_set_endpoints_rejects_out_of_bounds_atomically(self) -> None:
        maze = Maze(3, 3)
        original_endpoints = (maze.start, maze.goal)

        for invalid in ((-1, 0), (0, -1), (3, 0), (0, 3)):
            for change_start in (True, False):
                with self.subTest(invalid=invalid, change_start=change_start):
                    start = invalid if change_start else (0, 1)
                    goal = (2, 1) if change_start else invalid
                    with self.assertRaises(IndexError):
                        maze.set_endpoints(start, goal)
                    self.assertEqual((maze.start, maze.goal), original_endpoints)

    def test_set_endpoints_rejects_malformed_coordinates_atomically(self) -> None:
        maze = Maze(3, 3)
        original_endpoints = (maze.start, maze.goal)

        for invalid in (
            None,
            [0, 1],
            (1,),
            (1, 2, 0),
            (1.5, 0),
            ("1", 0),
            (True, 0),
            (0, False),
        ):
            for change_start in (True, False):
                with self.subTest(invalid=invalid, change_start=change_start):
                    start = invalid if change_start else (0, 1)
                    goal = (2, 1) if change_start else invalid
                    with self.assertRaises(TypeError):
                        maze.set_endpoints(start, goal)
                    self.assertEqual((maze.start, maze.goal), original_endpoints)

    def test_set_endpoints_allows_identical_positions(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (1, 1))

        self.assertEqual((maze.start, maze.goal), ((1, 1), (1, 1)))
        with self.assertRaises(ValueError):
            maze.set_wall((1, 1))

        single = Maze(1, 1)
        self.assertIsNone(single.set_endpoints((0, 0), (0, 0)))
        self.assertEqual((single.start, single.goal), ((0, 0), (0, 0)))

    def test_relocated_endpoints_update_wall_protection(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((0, 1), (2, 1))

        maze.set_wall((0, 0))
        maze.set_wall((2, 2))
        self.assertTrue(maze.get_cell((0, 0)).is_wall)
        self.assertTrue(maze.get_cell((2, 2)).is_wall)

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                with self.assertRaises(ValueError):
                    maze.set_wall(position)
                self.assertFalse(maze.get_cell(position).is_wall)

    def test_reset_preserves_relocated_endpoints(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((0, 1), (2, 1))
        maze.set_cost(maze.start, 5)
        maze.set_cost(maze.goal, 7)
        maze.set_wall((1, 1))

        maze.reset()

        self.assertEqual((maze.start, maze.goal), ((0, 1), (2, 1)))
        self.assertEqual(maze.get_cell(maze.start), Cell())
        self.assertEqual(maze.get_cell(maze.goal), Cell())
        self.assertEqual(maze.get_cell((1, 1)), Cell())

    def test_snapshot_restoration_checks_relocated_endpoints(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((0, 1), (2, 1))
        maze.set_wall((0, 0))
        maze.set_wall((2, 2))
        saved = maze.snapshot()

        maze.reset()
        maze.restore_snapshot(saved)
        self.assertEqual(maze.snapshot(), saved)
        self.assertEqual((maze.start, maze.goal), ((0, 1), (2, 1)))

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                candidate = Maze(3, 3)
                candidate.set_wall(position)
                current_grid = maze.grid
                with self.assertRaises(ValueError):
                    maze.restore_snapshot(candidate.snapshot())
                self.assertIs(maze.grid, current_grid)
                self.assertEqual(maze.snapshot(), saved)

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

    def test_default_set_wall_places_wall(self) -> None:
        maze = Maze(3, 3)

        maze.set_wall((1, 1))

        self.assertTrue(maze.get_cell((1, 1)).is_wall)

    def test_explicit_true_places_wall(self) -> None:
        maze = Maze(3, 3)

        maze.set_wall((1, 1), True)

        self.assertTrue(maze.get_cell((1, 1)).is_wall)

    def test_false_removes_wall(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        maze.set_wall((1, 1), False)

        self.assertFalse(maze.get_cell((1, 1)).is_wall)

    def test_set_wall_replaces_cell_without_mutating_original(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        maze.set_wall((1, 1))

        self.assertIsNot(maze.get_cell((1, 1)), original)
        self.assertFalse(original.is_wall)

    def test_wall_changes_preserve_movement_cost(self) -> None:
        maze = Maze(3, 3)
        maze.grid[1][1] = Cell(cost=5)

        maze.set_wall((1, 1))
        self.assertTrue(maze.get_cell((1, 1)).is_wall)
        self.assertEqual(maze.get_cell((1, 1)).cost, 5)

        maze.set_wall((1, 1), False)
        self.assertFalse(maze.get_cell((1, 1)).is_wall)
        self.assertEqual(maze.get_cell((1, 1)).cost, 5)

    def test_wall_change_affects_only_target_cell(self) -> None:
        maze = Maze(3, 3)
        original_grid = [[cell for cell in row] for row in maze.grid]

        maze.set_wall((1, 1))

        for row in range(maze.rows):
            for column in range(maze.cols):
                if (row, column) != (1, 1):
                    self.assertIs(maze.grid[row][column], original_grid[row][column])
        self.assertEqual((maze.rows, maze.cols), (3, 3))

    def test_repeated_wall_placement_keeps_cell(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        wall = maze.get_cell((1, 1))

        maze.set_wall((1, 1))

        self.assertIs(maze.get_cell((1, 1)), wall)
        self.assertTrue(wall.is_wall)

    def test_repeated_wall_removal_keeps_cell(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_wall((1, 1), False)
        walkable = maze.get_cell((1, 1))

        maze.set_wall((1, 1), False)

        self.assertIs(maze.get_cell((1, 1)), walkable)
        self.assertFalse(walkable.is_wall)

    def test_start_and_goal_cannot_be_walls(self) -> None:
        maze = Maze(3, 3)

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                with self.assertRaisesRegex(
                    ValueError, "Cannot place a wall at the start or goal position"
                ):
                    maze.set_wall(position)
                self.assertFalse(maze.get_cell(position).is_wall)

    def test_single_cell_maze_rejects_wall_placement(self) -> None:
        maze = Maze(1, 1)

        with self.assertRaises(ValueError):
            maze.set_wall((0, 0))

        self.assertFalse(maze.get_cell((0, 0)).is_wall)

    def test_removing_wall_at_endpoints_is_permitted(self) -> None:
        maze = Maze(3, 3)

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                original = maze.get_cell(position)
                maze.set_wall(position, False)
                self.assertIs(maze.get_cell(position), original)

                row, column = position
                maze.grid[row][column] = Cell(is_wall=True, cost=5)
                maze.set_wall(position, False)
                self.assertFalse(maze.get_cell(position).is_wall)
                self.assertEqual(maze.get_cell(position).cost, 5)

    def test_invalid_wall_status_leaves_cell_unchanged(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        for is_wall in (0, 1, "yes", None):
            with self.subTest(is_wall=is_wall):
                with self.assertRaisesRegex(TypeError, "is_wall must be a boolean"):
                    maze.set_wall((1, 1), is_wall)
                self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_accepts_positive_integers(self) -> None:
        maze = Maze(3, 3)

        for cost in (1, 5, 100):
            with self.subTest(cost=cost):
                maze.set_cost((1, 1), cost)
                self.assertEqual(maze.get_cell((1, 1)).cost, cost)

    def test_set_cost_can_update_cell_multiple_times(self) -> None:
        maze = Maze(3, 3)

        for cost in (3, 7, 1):
            maze.set_cost((1, 1), cost)

        self.assertEqual(maze.get_cell((1, 1)).cost, 1)

    def test_set_cost_can_reassign_same_cost(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 1), 5)

        maze.set_cost((1, 1), 5)

        self.assertEqual(maze.get_cell((1, 1)).cost, 5)

    def test_set_cost_replaces_cell_without_mutating_original(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        maze.set_cost((1, 1), 7)

        self.assertIsNot(maze.get_cell((1, 1)), original)
        self.assertEqual(original.cost, 1)

    def test_set_cost_preserves_walkable_status(self) -> None:
        maze = Maze(3, 3)

        maze.set_cost((1, 1), 7)

        self.assertFalse(maze.get_cell((1, 1)).is_wall)

    def test_set_cost_preserves_wall_status_and_cost_after_removal(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        maze.set_cost((1, 1), 7)

        self.assertTrue(maze.get_cell((1, 1)).is_wall)
        self.assertEqual(maze.get_cell((1, 1)).cost, 7)

        maze.set_wall((1, 1), False)

        self.assertFalse(maze.get_cell((1, 1)).is_wall)
        self.assertEqual(maze.get_cell((1, 1)).cost, 7)

    def test_set_cost_accepts_start_and_goal(self) -> None:
        maze = Maze(3, 3)
        start, goal = maze.start, maze.goal

        maze.set_cost(start, 3)
        maze.set_cost(goal, 5)

        self.assertEqual(maze.get_cell(start).cost, 3)
        self.assertEqual(maze.get_cell(goal).cost, 5)
        self.assertFalse(maze.get_cell(start).is_wall)
        self.assertFalse(maze.get_cell(goal).is_wall)
        self.assertEqual((maze.start, maze.goal), (start, goal))

    def test_set_cost_accepts_single_cell_maze(self) -> None:
        maze = Maze(1, 1)

        maze.set_cost((0, 0), 9)

        self.assertEqual(maze.get_cell(maze.start).cost, 9)

    def test_set_cost_rejects_non_positive_values_without_change(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        for cost in (0, -1, -10):
            with self.subTest(cost=cost):
                with self.assertRaisesRegex(ValueError, "cost must be positive"):
                    maze.set_cost((1, 1), cost)
                self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_rejects_float_without_change(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        with self.assertRaisesRegex(TypeError, "cost must be an integer"):
            maze.set_cost((1, 1), 3.5)

        self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_rejects_string_without_change(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        with self.assertRaisesRegex(TypeError, "cost must be an integer"):
            maze.set_cost((1, 1), "5")

        self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_rejects_booleans_without_change(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        for cost in (True, False):
            with self.subTest(cost=cost):
                with self.assertRaisesRegex(TypeError, "cost must be an integer"):
                    maze.set_cost((1, 1), cost)
                self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_rejects_none_without_change(self) -> None:
        maze = Maze(3, 3)
        original = maze.get_cell((1, 1))

        with self.assertRaisesRegex(TypeError, "cost must be an integer"):
            maze.set_cost((1, 1), None)

        self.assertIs(maze.get_cell((1, 1)), original)

    def test_set_cost_changes_only_target_cell(self) -> None:
        maze = Maze(3, 3)
        original_grid = [row[:] for row in maze.grid]
        start, goal = maze.start, maze.goal

        maze.set_cost((1, 1), 5)

        for row in range(maze.rows):
            for column in range(maze.cols):
                if (row, column) != (1, 1):
                    self.assertIs(maze.grid[row][column], original_grid[row][column])
                    self.assertEqual(maze.grid[row][column].cost, 1)
        self.assertEqual((maze.rows, maze.cols), (3, 3))
        self.assertEqual((maze.start, maze.goal), (start, goal))

    def test_set_cost_does_not_affect_other_maze_instances(self) -> None:
        first = Maze(3, 3)
        second = Maze(3, 3)
        original = second.get_cell((1, 1))

        first.set_cost((1, 1), 5)

        self.assertEqual(first.get_cell((1, 1)).cost, 5)
        self.assertIs(second.get_cell((1, 1)), original)
        self.assertEqual(second.get_cell((1, 1)).cost, 1)

    def test_get_cell_accepts_every_position_in_rectangular_maze(self) -> None:
        maze = Maze(3, 4)

        for row in range(maze.rows):
            for column in range(maze.cols):
                with self.subTest(position=(row, column)):
                    self.assertIs(maze.get_cell((row, column)), maze.grid[row][column])

    def test_get_cell_rejects_negative_positions(self) -> None:
        maze = Maze(3, 4)

        for position in ((-1, 0), (0, -1), (-1, -1)):
            with self.subTest(position=position):
                with self.assertRaises(IndexError) as error:
                    maze.get_cell(position)
                self.assertIn(str(position), str(error.exception))

    def test_get_cell_rejects_out_of_bounds_positions(self) -> None:
        maze = Maze(3, 4)

        for position in ((3, 0), (0, 4), (10, 10)):
            with self.subTest(position=position):
                with self.assertRaises(IndexError) as error:
                    maze.get_cell(position)
                self.assertIn(str(position), str(error.exception))

    def test_get_cell_rejects_malformed_positions(self) -> None:
        maze = Maze(3, 4)

        for position in (
            (1.5, 2),
            (1, 2.5),
            ("1", 2),
            (1, "2"),
            (True, 2),
            (1, False),
            (1,),
            (1, 2, 3),
            [1, 2],
            None,
        ):
            with self.subTest(position=position):
                with self.assertRaisesRegex(
                    TypeError, "^position must be a tuple of two integers$"
                ):
                    maze.get_cell(position)

    def test_invalid_positions_cannot_modify_cells(self) -> None:
        maze = Maze(3, 4)
        original_grid = [row[:] for row in maze.grid]
        invalid_positions = (
            ((-1, 0), IndexError),
            ((0, -1), IndexError),
            ((-1, -1), IndexError),
            ((3, 0), IndexError),
            ((0, 4), IndexError),
            ((10, 10), IndexError),
            ((True, 0), TypeError),
            ([0, 0], TypeError),
            (None, TypeError),
        )

        for method, arguments in ((maze.set_wall, ()), (maze.set_cost, (5,))):
            for position, error in invalid_positions:
                with self.subTest(method=method.__name__, position=position):
                    with self.assertRaises(error):
                        method(position, *arguments)
                    self.assertEqual(maze.grid, original_grid)

    def test_interior_neighbors_follow_cardinal_order(self) -> None:
        maze = Maze(3, 3)

        self.assertEqual(
            maze.get_neighbors((1, 1)),
            [(0, 1), (1, 2), (2, 1), (1, 0)],
        )

    def test_corner_neighbors_exclude_out_of_bounds_positions(self) -> None:
        maze = Maze(3, 3)

        self.assertEqual(maze.get_neighbors((0, 0)), [(0, 1), (1, 0)])
        self.assertEqual(maze.get_neighbors((2, 2)), [(1, 2), (2, 1)])

    def test_edge_cell_has_three_ordered_neighbors(self) -> None:
        maze = Maze(3, 3)

        self.assertEqual(maze.get_neighbors((0, 1)), [(0, 2), (1, 1), (0, 0)])

    def test_all_neighbors_are_cardinal_and_within_bounds(self) -> None:
        maze = Maze(3, 4)

        for row in range(maze.rows):
            for column in range(maze.cols):
                with self.subTest(position=(row, column)):
                    for neighbor_row, neighbor_column in maze.get_neighbors(
                        (row, column)
                    ):
                        self.assertTrue(0 <= neighbor_row < maze.rows)
                        self.assertTrue(0 <= neighbor_column < maze.cols)
                        self.assertEqual(
                            abs(neighbor_row - row) + abs(neighbor_column - column),
                            1,
                        )

    def test_walls_are_excluded_from_neighbors(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_wall((1, 2))

        self.assertEqual(maze.get_neighbors((1, 1)), [(2, 1), (1, 0)])

    def test_weighted_cells_remain_neighbors_in_direction_order(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((0, 1), 9)
        maze.set_cost((2, 1), 5)

        self.assertEqual(
            maze.get_neighbors((1, 1)),
            [(0, 1), (1, 2), (2, 1), (1, 0)],
        )

    def test_surrounded_cell_has_no_neighbors(self) -> None:
        maze = Maze(3, 3)
        for position in ((0, 1), (1, 2), (2, 1), (1, 0)):
            maze.set_wall(position)

        self.assertEqual(maze.get_neighbors((1, 1)), [])

    def test_wall_position_has_no_neighbors(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        self.assertEqual(maze.get_neighbors((1, 1)), [])
        self.assertTrue(maze.get_cell((1, 1)).is_wall)

    def test_single_cell_maze_has_no_neighbors(self) -> None:
        maze = Maze(1, 1)

        self.assertEqual(maze.get_neighbors((0, 0)), [])

    def test_single_row_neighbors(self) -> None:
        maze = Maze(1, 4)

        self.assertEqual(maze.get_neighbors((0, 1)), [(0, 2), (0, 0)])

    def test_single_column_neighbors(self) -> None:
        maze = Maze(4, 1)

        self.assertEqual(maze.get_neighbors((1, 0)), [(0, 0), (2, 0)])

    def test_get_neighbors_rejects_malformed_positions(self) -> None:
        maze = Maze(3, 3)

        for position in ((1.5, 0), (True, 0), (1,), (1, 2, 3), [1, 0], None):
            with self.subTest(position=position):
                with self.assertRaisesRegex(
                    TypeError, "^position must be a tuple of two integers$"
                ):
                    maze.get_neighbors(position)

    def test_get_neighbors_rejects_out_of_bounds_positions(self) -> None:
        maze = Maze(3, 3)

        for position in ((-1, 0), (0, -1), (3, 0), (0, 3)):
            with self.subTest(position=position):
                with self.assertRaises(IndexError):
                    maze.get_neighbors(position)

    def test_neighbor_lookup_is_repeatable_and_does_not_modify_grid(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_cost((2, 1), 8)
        original_grid = [row[:] for row in maze.grid]

        first = maze.get_neighbors((1, 1))
        second = maze.get_neighbors((1, 1))

        self.assertEqual(first, second)
        for row in range(maze.rows):
            for column in range(maze.cols):
                self.assertIs(maze.grid[row][column], original_grid[row][column])

    def test_move_supports_all_cardinal_directions(self) -> None:
        maze = Maze(5, 5)
        movements = (
            ((-1, 0), (1, 2)),
            ((0, 1), (2, 3)),
            ((1, 0), (3, 2)),
            ((0, -1), (2, 1)),
        )

        for direction, destination in movements:
            with self.subTest(direction=direction):
                self.assertEqual(maze.move((2, 2), direction), destination)

    def test_move_returns_none_at_all_boundaries(self) -> None:
        maze = Maze(3, 3)
        blocked_moves = (
            ((0, 1), (-1, 0)),
            ((1, 2), (0, 1)),
            ((2, 1), (1, 0)),
            ((1, 0), (0, -1)),
        )

        for position, direction in blocked_moves:
            with self.subTest(position=position, direction=direction):
                self.assertIsNone(maze.move(position, direction))

    def test_move_cannot_enter_wall(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 2))

        self.assertIsNone(maze.move((1, 1), (0, 1)))

    def test_move_cannot_leave_wall(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        self.assertIsNone(maze.move((1, 1), (0, 1)))

    def test_move_from_surrounded_cell_is_blocked(self) -> None:
        maze = Maze(3, 3)
        for position in ((0, 1), (1, 2), (2, 1), (1, 0)):
            maze.set_wall(position)

        for direction in ((-1, 0), (0, 1), (1, 0), (0, -1)):
            with self.subTest(direction=direction):
                self.assertIsNone(maze.move((1, 1), direction))

    def test_move_can_enter_weighted_cell(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 2), 9)

        self.assertEqual(maze.move((1, 1), (0, 1)), (1, 2))

    def test_move_rejects_unsupported_directions(self) -> None:
        maze = Maze(5, 5)

        for direction in ((0, 0), (1, 1), (-1, -1), (2, 0), (0, 3)):
            with self.subTest(direction=direction):
                with self.assertRaises(ValueError):
                    maze.move((2, 2), direction)

    def test_move_rejects_malformed_directions(self) -> None:
        maze = Maze(3, 3)

        for direction in (
            (1.5, 0),
            (0, 1.5),
            ("1", 0),
            (0, "1"),
            (True, 0),
            (0, False),
            (1,),
            (1, 0, 0),
            [1, 0],
            None,
        ):
            with self.subTest(direction=direction):
                with self.assertRaises(TypeError):
                    maze.move((1, 1), direction)

    def test_move_rejects_invalid_starting_positions(self) -> None:
        maze = Maze(3, 3)
        invalid_positions = (
            ((-1, 0), IndexError),
            ((0, -1), IndexError),
            ((3, 0), IndexError),
            ((0, 3), IndexError),
            ((1.5, 0), TypeError),
            ((True, 0), TypeError),
            ([1, 0], TypeError),
            (None, TypeError),
        )

        for position, error in invalid_positions:
            with self.subTest(position=position):
                with self.assertRaises(error):
                    maze.move(position, (0, 1))

    def test_single_cell_maze_cannot_move(self) -> None:
        maze = Maze(1, 1)

        for direction in ((-1, 0), (0, 1), (1, 0), (0, -1)):
            with self.subTest(direction=direction):
                self.assertIsNone(maze.move((0, 0), direction))

    def test_single_row_movement(self) -> None:
        maze = Maze(1, 4)

        self.assertEqual(maze.move((0, 1), (0, 1)), (0, 2))
        self.assertIsNone(maze.move((0, 1), (-1, 0)))

    def test_single_column_movement(self) -> None:
        maze = Maze(4, 1)

        self.assertEqual(maze.move((1, 0), (1, 0)), (2, 0))
        self.assertIsNone(maze.move((1, 0), (0, 1)))

    def test_move_allows_start_and_goal(self) -> None:
        maze = Maze(2, 2)

        self.assertEqual(maze.move(maze.start, (0, 1)), (0, 1))
        self.assertEqual(maze.move((0, 1), (1, 0)), maze.goal)

    def test_move_is_repeatable_and_read_only(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 2), 5)
        position = (1, 1)
        original_grid = [row[:] for row in maze.grid]
        start, goal = maze.start, maze.goal

        first = maze.move(position, (0, 1))
        second = maze.move(position, (0, 1))

        self.assertEqual(first, (1, 2))
        self.assertEqual(second, first)
        self.assertEqual(position, (1, 1))
        self.assertEqual((maze.start, maze.goal), (start, goal))
        for row in range(maze.rows):
            for column in range(maze.cols):
                self.assertIs(maze.grid[row][column], original_grid[row][column])

    def test_default_movement_cost_is_one(self) -> None:
        maze = Maze(3, 3)

        self.assertEqual(maze.get_movement_cost((1, 1), (1, 2)), 1)

    def test_weighted_destination_cost_is_returned(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 2), 7)

        self.assertEqual(maze.get_movement_cost((1, 1), (1, 2)), 7)

    def test_reverse_moves_use_their_own_destination_cost(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 1), 8)
        maze.set_cost((1, 2), 3)

        self.assertEqual(maze.get_movement_cost((1, 1), (1, 2)), 3)
        self.assertEqual(maze.get_movement_cost((1, 2), (1, 1)), 8)

    def test_start_cost_is_charged_only_when_entering_start(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.start, 9)
        maze.set_cost((0, 1), 3)

        self.assertEqual(maze.get_movement_cost(maze.start, (0, 1)), 3)
        self.assertEqual(maze.get_movement_cost((0, 1), maze.start), 9)

    def test_entering_goal_uses_goal_cost(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.goal, 5)

        self.assertEqual(maze.get_movement_cost((2, 1), maze.goal), 5)

    def test_movement_cost_rejects_wall_at_destination(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 2))

        with self.assertRaises(ValueError):
            maze.get_movement_cost((1, 1), (1, 2))

    def test_movement_cost_rejects_wall_at_source(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        with self.assertRaises(ValueError):
            maze.get_movement_cost((1, 1), (1, 2))

    def test_movement_cost_rejects_non_neighbor_destinations(self) -> None:
        maze = Maze(3, 3)

        for source, destination in (
            ((1, 1), (2, 2)),
            ((0, 0), (2, 2)),
            ((1, 1), (1, 1)),
        ):
            with self.subTest(source=source, destination=destination):
                with self.assertRaisesRegex(
                    ValueError, "destination is not a valid neighbor of source"
                ):
                    maze.get_movement_cost(source, destination)

    def test_movement_cost_rejects_malformed_source(self) -> None:
        maze = Maze(3, 3)

        for source in ([1, 1], (1.5, 1), (True, 1), (1,), None):
            with self.subTest(source=source):
                with self.assertRaises(TypeError):
                    maze.get_movement_cost(source, (1, 2))

    def test_movement_cost_rejects_malformed_destination(self) -> None:
        maze = Maze(3, 3)

        for destination in ([1, 2], (1.5, 2), (True, 2), (1,), None):
            with self.subTest(destination=destination):
                with self.assertRaises(TypeError):
                    maze.get_movement_cost((1, 1), destination)

    def test_movement_cost_rejects_out_of_bounds_source(self) -> None:
        maze = Maze(3, 3)

        for source in ((-1, 0), (3, 0), (0, 3)):
            with self.subTest(source=source):
                with self.assertRaises(IndexError):
                    maze.get_movement_cost(source, (1, 1))

    def test_movement_cost_rejects_out_of_bounds_destination(self) -> None:
        maze = Maze(3, 3)

        for destination in ((-1, 0), (3, 0), (0, 3)):
            with self.subTest(destination=destination):
                with self.assertRaises(IndexError):
                    maze.get_movement_cost((1, 1), destination)

    def test_destination_is_validated_before_neighbor_lookup(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        with self.assertRaises(IndexError):
            maze.get_movement_cost((1, 1), (3, 0))

    def test_movement_cost_works_in_single_row_and_column(self) -> None:
        row_maze = Maze(1, 3)
        row_maze.set_cost((0, 1), 4)
        column_maze = Maze(3, 1)
        column_maze.set_cost((1, 0), 6)

        self.assertEqual(row_maze.get_movement_cost((0, 0), (0, 1)), 4)
        self.assertEqual(column_maze.get_movement_cost((0, 0), (1, 0)), 6)

    def test_single_cell_maze_rejects_same_cell_movement_cost(self) -> None:
        maze = Maze(1, 1)

        with self.assertRaises(ValueError):
            maze.get_movement_cost((0, 0), (0, 0))

    def test_movement_cost_lookup_is_repeatable_and_read_only(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 2), 7)
        original_grid = [row[:] for row in maze.grid]
        start, goal = maze.start, maze.goal

        first = maze.get_movement_cost((1, 1), (1, 2))
        second = maze.get_movement_cost((1, 1), (1, 2))

        self.assertEqual(first, 7)
        self.assertEqual(second, first)
        self.assertEqual((maze.start, maze.goal), (start, goal))
        for row in range(maze.rows):
            for column in range(maze.cols):
                self.assertIs(maze.grid[row][column], original_grid[row][column])

    def test_reset_restores_every_cell_to_defaults(self) -> None:
        maze = Maze(4, 4)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 5)
        maze.set_wall((2, 2))
        maze.set_cost((1, 2), 9)

        maze.reset()

        for row in maze.grid:
            for cell in row:
                self.assertIsInstance(cell, Cell)
                self.assertFalse(cell.is_wall)
                self.assertEqual(cell.cost, 1)

    def test_reset_preserves_dimensions_and_endpoints(self) -> None:
        maze = Maze(4, 7)
        maze.set_wall((2, 3))
        start, goal = maze.start, maze.goal

        maze.reset()

        self.assertEqual((maze.rows, maze.cols), (4, 7))
        self.assertEqual(len(maze.grid), 4)
        self.assertTrue(all(len(row) == 7 for row in maze.grid))
        self.assertEqual((maze.start, maze.goal), (start, goal))

    def test_reset_restores_endpoint_cells(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.start, 5)
        maze.set_cost(maze.goal, 9)

        maze.reset()

        for position in (maze.start, maze.goal):
            with self.subTest(position=position):
                self.assertFalse(maze.get_cell(position).is_wall)
                self.assertEqual(maze.get_cell(position).cost, 1)

    def test_reset_empty_maze_returns_none(self) -> None:
        maze = Maze(3, 3)

        self.assertIsNone(maze.reset())
        self.assertTrue(all(cell == Cell() for row in maze.grid for cell in row))

    def test_repeated_resets_leave_maze_empty(self) -> None:
        maze = Maze(3, 3)

        for _ in range(3):
            maze.set_wall((1, 1))
            maze.set_cost((1, 1), 7)
            maze.reset()
            self.assertEqual(len(maze.grid), 3)
            self.assertTrue(all(len(row) == 3 for row in maze.grid))
            self.assertTrue(all(cell == Cell() for row in maze.grid for cell in row))

    def test_reset_single_cell_maze(self) -> None:
        maze = Maze(1, 1)
        maze.set_cost(maze.start, 9)

        maze.reset()

        self.assertEqual((maze.start, maze.goal), ((0, 0), (0, 0)))
        self.assertEqual(maze.get_cell((0, 0)), Cell())

    def test_reset_single_row_and_column_mazes(self) -> None:
        for rows, cols, position in ((1, 4, (0, 1)), (4, 1, (1, 0))):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                maze.set_wall(position)
                maze.set_cost(position, 6)

                maze.reset()

                self.assertEqual(len(maze.grid), rows)
                self.assertTrue(all(len(row) == cols for row in maze.grid))
                self.assertTrue(
                    all(cell == Cell() for row in maze.grid for cell in row)
                )

    def test_reset_rebuilds_independent_rows_and_cells(self) -> None:
        maze = Maze(3, 3)
        old_grid = maze.grid

        maze.reset()

        self.assertIsNot(maze.grid, old_grid)
        self.assertEqual(len({id(row) for row in maze.grid}), 3)
        self.assertEqual(len({id(cell) for row in maze.grid for cell in row}), 9)
        for row in range(maze.rows):
            self.assertIsNot(maze.grid[row], old_grid[row])
            for column in range(maze.cols):
                self.assertIsNot(maze.grid[row][column], old_grid[row][column])

        maze.set_wall((1, 1))
        self.assertTrue(maze.get_cell((1, 1)).is_wall)
        self.assertFalse(maze.get_cell((0, 1)).is_wall)
        self.assertFalse(maze.get_cell((2, 1)).is_wall)

    def test_reset_does_not_affect_other_maze(self) -> None:
        first = Maze(3, 3)
        second = Maze(3, 3)
        first.set_wall((1, 1))
        second.set_wall((1, 1))
        second.set_cost((1, 1), 8)

        first.reset()

        self.assertEqual(first.get_cell((1, 1)), Cell())
        self.assertEqual(second.get_cell((1, 1)), Cell(is_wall=True, cost=8))

    def test_existing_grid_operations_work_after_reset(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.reset()
        maze.set_cost((1, 1), 4)

        self.assertEqual(maze.get_neighbors((1, 0)), [(0, 0), (1, 1), (2, 0)])
        self.assertEqual(maze.move((1, 0), (0, 1)), (1, 1))
        self.assertEqual(maze.get_movement_cost((1, 0), (1, 1)), 4)

        maze.set_wall((1, 1))
        self.assertIsNone(maze.move((1, 0), (0, 1)))

    def test_snapshot_captures_grid_without_modifying_maze(self) -> None:
        maze = Maze(3, 4)
        maze.set_wall((1, 2))
        maze.set_cost((1, 2), 5)
        maze.set_cost(maze.start, 3)
        maze.set_cost(maze.goal, 9)
        original_grid = maze.grid

        saved: MazeSnapshot = maze.snapshot()

        self.assertIs(maze.grid, original_grid)
        self.assertIsInstance(saved, tuple)
        self.assertEqual(len(saved), 3)
        self.assertTrue(all(isinstance(row, tuple) and len(row) == 4 for row in saved))
        self.assertEqual(saved[1][2], Cell(is_wall=True, cost=5))
        self.assertEqual(saved[0][0], Cell(cost=3))
        self.assertEqual(saved[2][3], Cell(cost=9))
        self.assertEqual(saved[0][1], Cell())
        self.assertIs(saved[1][2], maze.get_cell((1, 2)))

    def test_snapshot_structure_and_cells_are_immutable(self) -> None:
        saved = Maze(2, 2).snapshot()

        with self.assertRaises(TypeError):
            saved[0][0] = Cell(cost=3)
        with self.assertRaises(FrozenInstanceError):
            saved[0][0].cost = 3

    def test_snapshot_survives_wall_cost_changes_and_reset(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 1), 5)
        saved = maze.snapshot()

        maze.set_cost((1, 1), 9)
        maze.set_wall((0, 1))
        self.assertEqual(saved[1][1].cost, 5)
        self.assertFalse(saved[0][1].is_wall)

        maze.reset()
        self.assertEqual(saved[1][1].cost, 5)
        self.assertFalse(saved[0][1].is_wall)

    def test_snapshots_compare_by_grid_contents(self) -> None:
        maze = Maze(3, 3)
        first = maze.snapshot()
        second = maze.snapshot()

        self.assertEqual(first, second)
        maze.set_wall((1, 1))
        self.assertNotEqual(first, maze.snapshot())

    def test_restore_snapshot_rebuilds_grid_and_preserves_maze_properties(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 6)
        maze.set_cost((0, 1), 7)
        maze.set_cost(maze.start, 3)
        maze.set_cost(maze.goal, 9)
        saved = maze.snapshot()
        start, goal = maze.start, maze.goal

        maze.reset()
        maze.set_wall((1, 2))
        old_grid = maze.grid
        result = maze.restore_snapshot(saved)

        self.assertIsNone(result)
        self.assertIsNot(maze.grid, old_grid)
        self.assertIsInstance(maze.grid, list)
        self.assertTrue(all(isinstance(row, list) for row in maze.grid))
        self.assertEqual(maze.snapshot(), saved)
        self.assertEqual((maze.rows, maze.cols), (3, 3))
        self.assertEqual((maze.start, maze.goal), (start, goal))
        self.assertIs(maze.get_cell((1, 1)), saved[1][1])
        self.assertEqual(maze.get_cell((1, 1)), Cell(is_wall=True, cost=6))
        self.assertEqual(maze.get_cell((0, 1)).cost, 7)
        self.assertEqual(maze.move(maze.start, (0, 1)), (0, 1))
        self.assertEqual(maze.get_movement_cost(maze.start, (0, 1)), 7)
        self.assertNotIn((1, 1), maze.get_neighbors((1, 0)))

    def test_restore_snapshot_is_reusable_and_does_not_change_snapshot(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 5)
        saved = maze.snapshot()

        for _ in range(2):
            maze.reset()
            maze.restore_snapshot(saved)
            self.assertEqual(maze.snapshot(), saved)

        maze.set_wall((1, 1), False)
        maze.set_cost((0, 1), 8)
        self.assertTrue(saved[1][1].is_wall)
        self.assertEqual(saved[0][1].cost, 5)

    def test_restore_rejects_invalid_structure_without_changing_maze(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 4)
        before = maze.snapshot()
        old_grid = maze.grid
        valid = Maze(3, 3).snapshot()
        invalid_snapshots = (
            None,
            [],
            valid[:2] + (list(valid[2]),),
            valid[:2] + (valid[2][:2] + (1,),),
        )

        for invalid in invalid_snapshots:
            with self.subTest(snapshot=invalid):
                with self.assertRaises(TypeError):
                    maze.restore_snapshot(invalid)
                self.assertIs(maze.grid, old_grid)
                self.assertEqual(maze.snapshot(), before)

    def test_restore_rejects_wrong_dimensions_without_changing_maze(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 1), 6)
        before = maze.snapshot()
        old_grid = maze.grid
        valid = Maze(3, 3).snapshot()
        invalid_snapshots = (
            valid[:2],
            valid + (valid[0],),
            valid[:2] + (valid[2][:2],),
            valid[:2] + (valid[2] + (Cell(),),),
        )

        for invalid in invalid_snapshots:
            with self.subTest(snapshot=invalid):
                with self.assertRaises(ValueError):
                    maze.restore_snapshot(invalid)
                self.assertIs(maze.grid, old_grid)
                self.assertEqual(maze.snapshot(), before)

    def test_restore_rejects_endpoint_walls_without_changing_maze(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((1, 1), 6)
        before = maze.snapshot()
        old_grid = maze.grid
        valid = Maze(3, 3).snapshot()
        invalid_snapshots = (
            ((Cell(is_wall=True),) + valid[0][1:],) + valid[1:],
            valid[:-1] + (valid[-1][:-1] + (Cell(is_wall=True),),),
        )

        for invalid in invalid_snapshots:
            with self.subTest(snapshot=invalid):
                with self.assertRaises(ValueError):
                    maze.restore_snapshot(invalid)
                self.assertIs(maze.grid, old_grid)
                self.assertEqual(maze.snapshot(), before)

    def test_snapshots_work_for_single_cell_row_and_column(self) -> None:
        for rows, cols, wall in ((1, 1, None), (1, 4, (0, 1)), (4, 1, (1, 0))):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                maze.set_cost(maze.goal, 8)
                if wall is not None:
                    maze.set_wall(wall)
                saved = maze.snapshot()

                maze.reset()
                maze.restore_snapshot(saved)

                self.assertEqual(maze.snapshot(), saved)
                self.assertEqual((maze.rows, maze.cols), (rows, cols))
                self.assertEqual(maze.get_cell(maze.goal).cost, 8)

    def test_restoring_snapshot_does_not_affect_other_maze(self) -> None:
        first = Maze(3, 3)
        second = Maze(3, 3)
        first.set_wall((1, 1))
        saved = first.snapshot()
        second.set_cost((1, 1), 7)
        second_before = second.snapshot()
        second_grid = second.grid

        first.reset()
        first.restore_snapshot(saved)

        self.assertEqual(first.snapshot(), saved)
        self.assertIs(second.grid, second_grid)
        self.assertEqual(second.snapshot(), second_before)

    def test_to_json_serializes_default_rectangular_maze(self) -> None:
        maze = Maze(3, 4)

        serialized = maze.to_json()
        data = json.loads(serialized)

        self.assertIsInstance(serialized, str)
        self.assertEqual(set(data), {"rows", "cols", "start", "goal", "grid"})
        self.assertEqual((data["rows"], data["cols"]), (3, 4))
        self.assertEqual(data["start"], [0, 0])
        self.assertEqual(data["goal"], [2, 3])
        self.assertIsInstance(data["grid"], list)
        self.assertEqual(len(data["grid"]), 3)
        self.assertTrue(
            all(isinstance(row, list) and len(row) == 4 for row in data["grid"])
        )
        self.assertTrue(
            all(
                cell == {"is_wall": False, "cost": 1}
                and type(cell["is_wall"]) is bool
                and type(cell["cost"]) is int
                for row in data["grid"]
                for cell in row
            )
        )

    def test_to_json_preserves_walls_weights_and_endpoint_costs(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 5)
        maze.set_cost((1, 2), 9)
        maze.set_cost(maze.start, 3)
        maze.set_cost(maze.goal, 7)

        grid = json.loads(maze.to_json())["grid"]

        self.assertEqual(grid[1][1], {"is_wall": True, "cost": 5})
        self.assertEqual(grid[1][2], {"is_wall": False, "cost": 9})
        self.assertEqual(grid[0][0], {"is_wall": False, "cost": 3})
        self.assertEqual(grid[2][2], {"is_wall": False, "cost": 7})
        self.assertEqual(grid[0][1], {"is_wall": False, "cost": 1})

    def test_to_json_reflects_current_cells(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 5)
        before = json.loads(maze.to_json())

        maze.set_wall((1, 1), False)
        maze.set_cost((1, 1), 8)
        after = json.loads(maze.to_json())

        self.assertEqual(before["grid"][1][1], {"is_wall": True, "cost": 5})
        self.assertEqual(after["grid"][1][1], {"is_wall": False, "cost": 8})
        self.assertNotEqual(before, after)

    def test_to_json_uses_current_endpoint_coordinates(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((0, 1), (2, 1))

        data = json.loads(maze.to_json())

        self.assertEqual(data["start"], [0, 1])
        self.assertEqual(data["goal"], [2, 1])

    def test_to_json_is_deterministic_and_read_only(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 6)
        saved = maze.snapshot()
        original_grid = maze.grid
        original_rows = tuple(maze.grid)
        dimensions = (maze.rows, maze.cols)
        endpoints = (maze.start, maze.goal)

        first = maze.to_json()
        second = maze.to_json()

        self.assertEqual(first, second)
        self.assertIs(maze.grid, original_grid)
        for row, original_row in zip(maze.grid, original_rows):
            self.assertIs(row, original_row)
        self.assertEqual(maze.snapshot(), saved)
        self.assertEqual((maze.rows, maze.cols), dimensions)
        self.assertEqual((maze.start, maze.goal), endpoints)

    def test_to_json_handles_single_cell_row_and_column(self) -> None:
        for rows, cols, wall in ((1, 1, None), (1, 4, (0, 1)), (4, 1, (1, 0))):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                maze.set_cost(maze.goal, 8)
                if wall is not None:
                    maze.set_wall(wall)

                data = json.loads(maze.to_json())

                self.assertEqual((data["rows"], data["cols"]), (rows, cols))
                self.assertEqual(data["start"], [0, 0])
                self.assertEqual(data["goal"], [rows - 1, cols - 1])
                self.assertEqual(len(data["grid"]), rows)
                self.assertTrue(all(len(row) == cols for row in data["grid"]))
                self.assertEqual(data["grid"][rows - 1][cols - 1]["cost"], 8)
                if wall is not None:
                    row, column = wall
                    self.assertTrue(data["grid"][row][column]["is_wall"])

    def test_to_json_serializes_restored_snapshot(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 7)
        saved = maze.snapshot()
        expected = json.loads(maze.to_json())

        maze.reset()
        maze.restore_snapshot(saved)

        self.assertEqual(json.loads(maze.to_json()), expected)

    def test_from_json_round_trips_default_maze(self) -> None:
        original = Maze(3, 4)

        restored = Maze.from_json(original.to_json())

        self.assertIsInstance(restored, Maze)
        self.assertEqual((restored.rows, restored.cols), (3, 4))
        self.assertEqual(
            (restored.start, restored.goal),
            (original.start, original.goal),
        )
        self.assertEqual(restored.snapshot(), original.snapshot())
        self.assertEqual(restored.to_json(), original.to_json())
        self.assertIsNot(restored.grid, original.grid)
        self.assertIsNot(restored.grid[0], original.grid[0])
        self.assertIsNot(restored.get_cell((0, 0)), original.get_cell((0, 0)))

    def test_from_json_preserves_walls_costs_and_layout(self) -> None:
        original = Maze(3, 4)
        original.set_wall((1, 2))
        original.set_cost((1, 2), 5)
        original.set_cost((0, 2), 7)
        original.set_cost(original.start, 3)
        original.set_cost(original.goal, 9)

        restored = Maze.from_json(original.to_json())

        self.assertEqual(restored.snapshot(), original.snapshot())
        self.assertEqual(restored.get_cell((1, 2)), Cell(is_wall=True, cost=5))
        self.assertEqual(restored.get_cell((0, 2)), Cell(cost=7))
        self.assertEqual(restored.get_cell(restored.start), Cell(cost=3))
        self.assertEqual(restored.get_cell(restored.goal), Cell(cost=9))
        self.assertEqual(restored.get_cell((2, 0)), Cell())
        self.assertEqual(restored.to_json(), original.to_json())

    def test_from_json_preserves_nondefault_endpoints(self) -> None:
        original = Maze(3, 3)
        original.set_endpoints((0, 1), (2, 1))
        original.set_wall((0, 0))
        original.set_wall((2, 2))
        original.set_cost(original.start, 4)

        restored = Maze.from_json(original.to_json())

        self.assertEqual(restored.start, (0, 1))
        self.assertEqual(restored.goal, (2, 1))
        self.assertEqual(restored.snapshot(), original.snapshot())
        self.assertEqual(restored.to_json(), original.to_json())
        self.assertTrue(restored.get_cell((0, 0)).is_wall)
        self.assertTrue(restored.get_cell((2, 2)).is_wall)
        self.assertFalse(restored.get_cell(restored.start).is_wall)
        self.assertFalse(restored.get_cell(restored.goal).is_wall)

    def test_from_json_loads_single_cell_row_and_column(self) -> None:
        for rows, cols, wall in ((1, 1, None), (1, 4, (0, 1)), (4, 1, (1, 0))):
            with self.subTest(rows=rows, cols=cols):
                original = Maze(rows, cols)
                original.set_cost(original.goal, 8)
                if wall is not None:
                    original.set_wall(wall)

                restored = Maze.from_json(original.to_json())

                self.assertEqual(restored.snapshot(), original.snapshot())
                self.assertEqual(
                    (restored.start, restored.goal),
                    (original.start, original.goal),
                )
                self.assertEqual(restored.to_json(), original.to_json())

    def test_from_json_creates_independent_maze(self) -> None:
        original = Maze(3, 3)
        original.set_wall((1, 1))
        original.set_cost((0, 1), 5)
        original_state = original.snapshot()

        restored = Maze.from_json(original.to_json())
        restored.set_wall((1, 1), False)
        restored.set_cost((0, 1), 9)

        self.assertEqual(original.snapshot(), original_state)
        self.assertEqual(original.get_cell((1, 1)), Cell(is_wall=True))
        self.assertEqual(original.get_cell((0, 1)), Cell(cost=5))
        self.assertEqual(restored.get_cell((1, 1)), Cell())
        self.assertEqual(restored.get_cell((0, 1)), Cell(cost=9))

    def test_from_json_rejects_nonstring_and_malformed_json(self) -> None:
        for invalid in (None, b"{}", 1, []):
            with self.subTest(input=invalid):
                with self.assertRaises(TypeError):
                    Maze.from_json(invalid)

        for invalid in ("", "{invalid json}", "{"):
            with self.subTest(input=invalid):
                with self.assertRaises(ValueError):
                    Maze.from_json(invalid)

        for invalid in ("[]", "null", "3", '"maze"'):
            with self.subTest(input=invalid):
                with self.assertRaises(TypeError):
                    Maze.from_json(invalid)

    def test_from_json_rejects_missing_or_extra_top_level_fields(self) -> None:
        valid = json.loads(Maze(3, 3).to_json())

        for field in valid:
            with self.subTest(missing=field):
                data = valid.copy()
                del data[field]
                with self.assertRaises(ValueError):
                    Maze.from_json(json.dumps(data))

        data = valid.copy()
        data["extra"] = 1
        with self.assertRaises(ValueError):
            Maze.from_json(json.dumps(data))

    def test_from_json_reuses_dimension_validation(self) -> None:
        valid = Maze(3, 3).to_json()
        invalid_values = (
            (0, ValueError),
            (-1, ValueError),
            (3.0, TypeError),
            ("3", TypeError),
            (True, TypeError),
            (False, TypeError),
            (None, TypeError),
        )

        for field in ("rows", "cols"):
            for value, error in invalid_values:
                with self.subTest(field=field, value=value):
                    data = json.loads(valid)
                    data[field] = value
                    with self.assertRaises(error):
                        Maze.from_json(json.dumps(data))

    def test_from_json_rejects_invalid_endpoint_coordinates(self) -> None:
        valid = Maze(3, 3).to_json()
        invalid_values = (
            (None, TypeError),
            ("0,0", TypeError),
            ([0], TypeError),
            ([0, 0, 0], TypeError),
            ([True, 0], TypeError),
            ([0, False], TypeError),
            ([0.5, 0], TypeError),
            (["0", 0], TypeError),
            ([-1, 0], ValueError),
            ([0, -1], ValueError),
            ([3, 0], ValueError),
            ([0, 3], ValueError),
        )

        for field in ("start", "goal"):
            for value, error in invalid_values:
                with self.subTest(field=field, value=value):
                    data = json.loads(valid)
                    data[field] = value
                    with self.assertRaises(error):
                        Maze.from_json(json.dumps(data))

    def test_from_json_rejects_invalid_grid_structure(self) -> None:
        valid = json.loads(Maze(3, 3).to_json())
        grid = valid["grid"]
        invalid_grids = (
            (None, TypeError),
            ({}, TypeError),
            (grid[:2], ValueError),
            (grid + [grid[0]], ValueError),
            (grid[:2] + [None], TypeError),
            (grid[:2] + [grid[2][:2]], ValueError),
            (grid[:2] + [grid[2] + [grid[2][0]]], ValueError),
        )

        for invalid, error in invalid_grids:
            with self.subTest(grid=invalid):
                data = valid.copy()
                data["grid"] = invalid
                with self.assertRaises(error):
                    Maze.from_json(json.dumps(data))

    def test_from_json_rejects_malformed_cells(self) -> None:
        valid = Maze(3, 3).to_json()
        invalid_cells = (
            (None, TypeError),
            ([], TypeError),
            ({}, ValueError),
            ({"is_wall": False}, ValueError),
            ({"cost": 1}, ValueError),
            ({"is_wall": False, "cost": 1, "extra": 1}, ValueError),
            ({"is_wall": "false", "cost": 1}, TypeError),
            ({"is_wall": 0, "cost": 1}, TypeError),
            ({"is_wall": None, "cost": 1}, TypeError),
            ({"is_wall": False, "cost": 0}, ValueError),
            ({"is_wall": False, "cost": -1}, ValueError),
            ({"is_wall": False, "cost": True}, TypeError),
            ({"is_wall": False, "cost": 1.5}, TypeError),
            ({"is_wall": False, "cost": "5"}, TypeError),
            ({"is_wall": False, "cost": None}, TypeError),
        )

        for invalid, error in invalid_cells:
            with self.subTest(cell=invalid):
                data = json.loads(valid)
                data["grid"][1][1] = invalid
                with self.assertRaises(error):
                    Maze.from_json(json.dumps(data))

    def test_from_json_rejects_walled_endpoints(self) -> None:
        valid = Maze(3, 3).to_json()

        for endpoint in ("start", "goal"):
            with self.subTest(endpoint=endpoint):
                data = json.loads(valid)
                row, column = data[endpoint]
                data["grid"][row][column]["is_wall"] = True
                with self.assertRaises(ValueError):
                    Maze.from_json(json.dumps(data))

        data = json.loads(valid)
        data["start"] = [0, 1]
        data["grid"][0][1]["is_wall"] = True
        with self.assertRaises(ValueError):
            Maze.from_json(json.dumps(data))

    def test_loaded_maze_supports_existing_grid_operations(self) -> None:
        original = Maze(3, 3)
        original.set_wall((1, 1))
        original.set_cost((0, 1), 7)
        loaded = Maze.from_json(original.to_json())

        self.assertNotIn((1, 1), loaded.get_neighbors((1, 0)))
        self.assertEqual(loaded.move(loaded.start, (0, 1)), (0, 1))
        self.assertEqual(loaded.get_movement_cost(loaded.start, (0, 1)), 7)

        loaded.set_wall((1, 1), False)
        loaded.set_cost((1, 1), 4)
        saved = loaded.snapshot()
        loaded.reset()
        self.assertEqual(loaded.get_cell((1, 1)), Cell())
        loaded.restore_snapshot(saved)
        self.assertEqual(loaded.get_cell((1, 1)), Cell(cost=4))
