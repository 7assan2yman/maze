import unittest

from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult


class TestCalculatePathCost(unittest.TestCase):
    def test_default_path_cost_is_number_of_movements(self) -> None:
        maze = Maze(3, 3)
        path = ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2))

        cost = calculate_path_cost(maze, path)

        self.assertEqual(cost, 4)
        self.assertIsInstance(cost, int)

    def test_direct_movement_costs_one(self) -> None:
        self.assertEqual(calculate_path_cost(Maze(2, 2), ((0, 0), (0, 1))), 1)

    def test_single_coordinate_has_zero_cost_even_when_weighted(self) -> None:
        for maze, position in ((Maze(1, 1), (0, 0)), (Maze(3, 3), (1, 1))):
            with self.subTest(dimensions=(maze.rows, maze.cols), position=position):
                maze.set_cost(position, 9)
                self.assertEqual(calculate_path_cost(maze, (position,)), 0)

    def test_weighted_start_is_not_charged_initially(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost(maze.start, 9)

        self.assertEqual(calculate_path_cost(maze, ((0, 0), (0, 1))), 1)

    def test_weighted_and_default_destinations_are_charged(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((0, 1), 5)
        maze.set_cost((1, 1), 3)
        maze.set_cost((2, 1), 7)
        path = ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2))

        self.assertEqual(calculate_path_cost(maze, path), 16)

    def test_weighted_goal_is_charged_when_entered(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.goal, 7)
        path = ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2))

        self.assertEqual(calculate_path_cost(maze, path), 10)

    def test_reverse_movement_charges_its_destination(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost((0, 0), 8)
        maze.set_cost((0, 1), 5)

        self.assertEqual(calculate_path_cost(maze, ((0, 1), (0, 0))), 8)
        self.assertEqual(calculate_path_cost(maze, ((0, 0), (0, 1))), 5)

    def test_revisiting_a_cell_charges_its_cost_again(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((0, 1), 5)
        maze.set_cost((1, 1), 3)
        path = ((0, 0), (0, 1), (1, 1), (0, 1))

        self.assertEqual(calculate_path_cost(maze, path), 13)

    def test_reentering_weighted_start_charges_its_cost(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.start, 8)
        path = ((0, 0), (0, 1), (0, 0), (1, 0))

        self.assertEqual(calculate_path_cost(maze, path), 10)

    def test_partial_path_needs_no_maze_endpoints(self) -> None:
        maze = Maze(5, 5)
        path = ((2, 1), (2, 2), (3, 2))

        self.assertNotEqual(path[0], maze.start)
        self.assertNotEqual(path[-1], maze.goal)
        self.assertEqual(calculate_path_cost(maze, path), 2)

    def test_single_row_column_and_rectangular_mazes(self) -> None:
        cases = (
            (Maze(1, 3), ((0, 0), (0, 1), (0, 2)), 2),
            (Maze(3, 1), ((0, 0), (1, 0), (2, 0)), 2),
            (Maze(2, 4), ((0, 0), (1, 0), (1, 1), (1, 2)), 3),
        )

        for maze, path, expected in cases:
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                self.assertEqual(calculate_path_cost(maze, path), expected)

    def test_large_integer_cost_is_preserved(self) -> None:
        maze = Maze(1, 2)
        large_cost = 10**30
        maze.set_cost((0, 1), large_cost)

        self.assertEqual(calculate_path_cost(maze, ((0, 0), (0, 1))), large_cost)

    def test_empty_path_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            calculate_path_cost(Maze(1, 1), ())

    def test_paths_containing_walls_are_rejected(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        for path in (
            ((0, 1), (1, 1), (2, 1)),
            ((1, 1),),
            ((1, 1), (1, 2)),
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    calculate_path_cost(maze, path)

    def test_illegal_movements_are_rejected(self) -> None:
        maze = Maze(3, 3)

        for path in (
            ((0, 0), (1, 1)),
            ((0, 0), (0, 2)),
            ((0, 0), (0, 0)),
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    calculate_path_cost(maze, path)

    def test_out_of_bounds_coordinates_are_rejected(self) -> None:
        maze = Maze(3, 3)

        for path in (
            ((-1, 0),),
            ((0, 0), (0, 1), (0, 3)),
            ((0, 0), (3, 0)),
        ):
            with self.subTest(path=path):
                with self.assertRaises(IndexError):
                    calculate_path_cost(maze, path)

    def test_malformed_coordinates_are_rejected(self) -> None:
        maze = Maze(3, 3)
        valid_path = ((0, 0), (0, 1), (1, 1))

        for coordinate in (
            None,
            (1,),
            (1, 2, 3),
            [1, 2],
            (1.5, 2),
            ("1", 2),
            (True, 2),
            (1, False),
        ):
            for index in range(len(valid_path)):
                with self.subTest(coordinate=coordinate, index=index):
                    path = valid_path[:index] + (coordinate,) + valid_path[index + 1:]
                    with self.assertRaises(TypeError):
                        calculate_path_cost(maze, path)

    def test_invalid_maze_arguments_are_rejected(self) -> None:
        for maze in (None, "maze", 123):
            with self.subTest(maze=maze):
                with self.assertRaises(TypeError):
                    calculate_path_cost(maze, ((0, 0),))

    def test_path_must_be_a_tuple(self) -> None:
        maze = Maze(2, 2)

        for path in ([(0, 0), (0, 1)], None, "invalid"):
            with self.subTest(path=path):
                with self.assertRaises(TypeError):
                    calculate_path_cost(maze, path)

    def test_calculation_preserves_maze_and_path_and_is_repeatable(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost((0, 1), 5)
        maze.set_wall((2, 1))
        path = ((0, 0), (0, 1), (1, 1))
        original_path = tuple(path)
        original_grid = maze.grid
        original_snapshot = maze.snapshot()
        original_endpoints = (maze.start, maze.goal)

        first = calculate_path_cost(maze, path)
        second = calculate_path_cost(maze, path)

        self.assertEqual((first, second), (6, 6))
        self.assertIs(maze.grid, original_grid)
        self.assertEqual(maze.snapshot(), original_snapshot)
        self.assertEqual((maze.start, maze.goal), original_endpoints)
        self.assertEqual(path, original_path)

    def test_reconstructed_and_search_result_paths_can_be_evaluated(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost((0, 1), 5)
        maze.set_cost((1, 1), 3)
        parents = {(0, 0): None, (0, 1): (0, 0), (1, 1): (0, 1)}
        path = reconstruct_path(parents, maze.start, maze.goal)
        result = SearchResult(found=True, path=path)

        self.assertEqual(calculate_path_cost(maze, path), 8)
        self.assertEqual(calculate_path_cost(maze, result.path), 8)
        with self.assertRaises(ValueError):
            calculate_path_cost(maze, SearchResult(found=False).path)
