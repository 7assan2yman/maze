import unittest

from maze.cell import Cell
from maze.maze import Maze
from maze.search.validation import validate_search_endpoints


class TestValidateSearchEndpoints(unittest.TestCase):
    def test_default_rectangular_and_relocated_endpoints_are_valid(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((0, 1), (2, 1))

        for maze in (Maze(3, 3), Maze(2, 4), relocated):
            with self.subTest(
                dimensions=(maze.rows, maze.cols),
                endpoints=(maze.start, maze.goal),
            ):
                grid = maze.grid
                snapshot = maze.snapshot()
                endpoints = (maze.start, maze.goal)

                self.assertIsNone(validate_search_endpoints(maze))
                self.assertIs(maze.grid, grid)
                self.assertEqual(maze.snapshot(), snapshot)
                self.assertEqual((maze.start, maze.goal), endpoints)

    def test_weighted_start_and_goal_are_valid(self) -> None:
        maze = Maze(3, 3)
        maze.set_cost(maze.start, 5)
        maze.set_cost(maze.goal, 9)
        before = maze.snapshot()

        self.assertIsNone(validate_search_endpoints(maze))
        self.assertEqual(maze.snapshot(), before)
        self.assertEqual(maze.get_cell(maze.start).cost, 5)
        self.assertEqual(maze.get_cell(maze.goal).cost, 9)

    def test_identical_start_and_goal_are_valid(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                self.assertEqual(maze.start, maze.goal)
                self.assertIsNone(validate_search_endpoints(maze))

    def test_unreachable_goal_does_not_invalidate_endpoints(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_wall((1, 0))
        before = maze.snapshot()

        self.assertIsNone(validate_search_endpoints(maze))
        self.assertEqual(maze.snapshot(), before)

    def test_wall_at_either_endpoint_is_rejected_without_mutation(self) -> None:
        for endpoint in ("start", "goal"):
            with self.subTest(endpoint=endpoint):
                maze = Maze(3, 3)
                row, column = getattr(maze, endpoint)
                maze.grid[row][column] = Cell(is_wall=True)
                grid = maze.grid
                before = (maze.snapshot(), maze.start, maze.goal)

                with self.assertRaisesRegex(
                    ValueError, f"^{endpoint} position cannot be a wall$"
                ):
                    validate_search_endpoints(maze)

                self.assertIs(maze.grid, grid)
                self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_invalid_maze_arguments_are_rejected(self) -> None:
        for value in (None, "maze", 123, []):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    validate_search_endpoints(value)

    def test_malformed_endpoints_are_rejected_without_mutation(self) -> None:
        invalid_coordinates = (
            None,
            [0, 0],
            (1,),
            (1, 2, 3),
            (1.5, 0),
            ("1", 0),
            (True, 0),
            (1, False),
        )

        for endpoint in ("start", "goal"):
            for coordinate in invalid_coordinates:
                with self.subTest(endpoint=endpoint, coordinate=coordinate):
                    maze = Maze(3, 3)
                    setattr(maze, f"_{endpoint}", coordinate)
                    before = (maze.snapshot(), maze.start, maze.goal)

                    with self.assertRaises(TypeError):
                        validate_search_endpoints(maze)

                    self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_out_of_bounds_endpoints_are_rejected_without_mutation(self) -> None:
        for endpoint in ("start", "goal"):
            for coordinate in ((-1, 0), (0, -1), (3, 0), (0, 3)):
                with self.subTest(endpoint=endpoint, coordinate=coordinate):
                    maze = Maze(3, 3)
                    setattr(maze, f"_{endpoint}", coordinate)
                    before = (maze.snapshot(), maze.start, maze.goal)

                    with self.assertRaises(IndexError):
                        validate_search_endpoints(maze)

                    self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_repeated_validation_is_consistent(self) -> None:
        maze = Maze(3, 3)
        before = maze.snapshot()

        for _ in range(2):
            self.assertIsNone(validate_search_endpoints(maze))
            self.assertEqual(maze.snapshot(), before)

    def test_json_restored_maze_has_valid_endpoints(self) -> None:
        original = Maze(3, 3)
        original.set_endpoints((0, 1), (2, 1))
        original.set_cost(original.start, 5)
        original.set_cost(original.goal, 9)
        restored = Maze.from_json(original.to_json())

        self.assertIsNone(validate_search_endpoints(restored))
        self.assertEqual((restored.start, restored.goal), ((0, 1), (2, 1)))

    def test_relocated_endpoints_remain_valid_after_reset(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((0, 1), (2, 1))
        maze.set_wall((1, 1))
        maze.reset()

        self.assertIsNone(validate_search_endpoints(maze))
        self.assertEqual((maze.start, maze.goal), ((0, 1), (2, 1)))
