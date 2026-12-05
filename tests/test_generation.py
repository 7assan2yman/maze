"""Tests for solvable random maze generation."""

import random
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from maze.cell import Cell
from maze.generation import generate_maze
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.bfs import BreadthFirstSearch
from maze.search.dfs import DepthFirstSearch
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.ucs import UniformCostSearch


ALGORITHMS = (
    BreadthFirstSearch,
    DepthFirstSearch,
    UniformCostSearch,
    GreedyBestFirstSearch,
    AStarSearch,
)


class TestGenerateMaze(unittest.TestCase):
    def assert_valid_path(self, maze: Maze, path: tuple[tuple[int, int], ...]) -> None:
        self.assertTrue(path)
        self.assertEqual(path[0], maze.start)
        self.assertEqual(path[-1], maze.goal)
        for source, destination in zip(path, path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))
            self.assertEqual(maze.get_movement_cost(source, destination), 1)

    def test_returns_new_maze_with_requested_dimensions_and_endpoints(self) -> None:
        maze = generate_maze(3, 5, seed=42)

        self.assertIsInstance(maze, Maze)
        self.assertEqual((maze.rows, maze.cols), (3, 5))
        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (2, 4))
        self.assertFalse(maze.get_cell(maze.start).is_wall)
        self.assertFalse(maze.get_cell(maze.goal).is_wall)

    def test_dimension_errors_match_maze_constructor(self) -> None:
        cases = (
            (0, 3, ValueError),
            (3, -1, ValueError),
            (1.5, 3, TypeError),
            (3, False, TypeError),
        )
        for rows, cols, error_type in cases:
            with self.subTest(rows=rows, cols=cols):
                with self.assertRaises(error_type) as baseline:
                    Maze(rows, cols)
                with self.assertRaises(error_type) as generated:
                    generate_maze(rows, cols)
                self.assertEqual(str(generated.exception), str(baseline.exception))

    def test_valid_wall_probabilities(self) -> None:
        for probability in (0, 1, 0.0, 0.3, 1.0):
            with self.subTest(probability=probability):
                maze = generate_maze(2, 3, wall_probability=probability, seed=42)
                self.assertTrue(BreadthFirstSearch().search(maze).found)

    def test_invalid_wall_probability_types(self) -> None:
        for probability in (True, False, None, "0.3", [], {}, 0.3 + 0j):
            with self.subTest(probability=probability):
                with self.assertRaises(TypeError):
                    generate_maze(2, 2, wall_probability=probability)

    def test_out_of_range_and_nonfinite_wall_probabilities(self) -> None:
        for probability in (-0.1, 1.1, float("nan"), float("inf"), -float("inf")):
            with self.subTest(probability=probability):
                with self.assertRaises(ValueError):
                    generate_maze(2, 2, wall_probability=probability)

    def test_valid_seeds(self) -> None:
        for seed in (None, 0, 42, -1, 2**100):
            with self.subTest(seed=seed):
                self.assertIsInstance(generate_maze(2, 3, seed=seed), Maze)

    def test_invalid_seed_types(self) -> None:
        for seed in (True, False, 1.5, "42", [], {}):
            with self.subTest(seed=seed):
                with self.assertRaises(TypeError):
                    generate_maze(2, 2, seed=seed)

    def test_same_seed_creates_equal_independent_mazes(self) -> None:
        first = generate_maze(10, 10, seed=42)
        second = generate_maze(10, 10, seed=42)

        self.assertEqual(first.to_json(), second.to_json())
        self.assertIsNot(first, second)
        self.assertIsNot(first.grid, second.grid)
        for first_row, second_row in zip(first.grid, second.grid):
            self.assertIsNot(first_row, second_row)
        self.assertIsNot(first.get_cell((0, 1)), second.get_cell((0, 1)))

        unchanged = second.to_json()
        position = (0, 1)
        first.set_wall(position, not first.get_cell(position).is_wall)
        self.assertNotEqual(first.to_json(), unchanged)
        self.assertEqual(second.to_json(), unchanged)

    def test_interleaved_calls_do_not_affect_seeded_layout(self) -> None:
        expected = generate_maze(10, 10, wall_probability=0.6, seed=-1).to_json()
        generate_maze(8, 12, seed=123)
        generate_maze(5, 5)

        self.assertEqual(
            generate_maze(10, 10, wall_probability=0.6, seed=-1).to_json(),
            expected,
        )

    def test_generation_does_not_change_global_random_state(self) -> None:
        before = random.getstate()

        generate_maze(8, 8, seed=42)
        generate_maze(8, 8)

        self.assertEqual(random.getstate(), before)

    def test_fixed_seeds_produce_more_than_one_layout(self) -> None:
        layouts = {
            generate_maze(10, 10, wall_probability=0.6, seed=seed).to_json()
            for seed in (0, 1, 2, 42, 123, -1)
        }
        self.assertGreater(len(layouts), 1)

    def test_zero_probability_leaves_every_cell_open(self) -> None:
        maze = generate_maze(5, 5, wall_probability=0.0, seed=42)

        self.assertTrue(all(not cell.is_wall for row in maze.grid for cell in row))
        self.assertTrue(BreadthFirstSearch().search(maze).found)

    def test_wall_probability_applies_only_outside_protected_path(self) -> None:
        with patch("maze.generation.Random") as random_type:
            rng = random_type.return_value
            rng.choice.side_effect = lambda neighbors: neighbors[0]
            rng.random.side_effect = (0.1, 0.3, 0.29, 0.9)

            maze = generate_maze(3, 3, wall_probability=0.3, seed=42)

        random_type.assert_called_once_with(42)
        self.assertEqual(rng.random.call_count, 4)
        walls = {
            (row, col)
            for row in range(3)
            for col in range(3)
            if maze.get_cell((row, col)).is_wall
        }
        self.assertEqual(walls, {(1, 0), (2, 0)})
        self.assert_valid_path(maze, BreadthFirstSearch().search(maze).path)

    def test_probability_one_walls_every_unprotected_cell(self) -> None:
        with patch("maze.generation.Random") as random_type:
            rng = random_type.return_value
            rng.choice.side_effect = lambda neighbors: neighbors[0]
            rng.random.return_value = 0.999

            maze = generate_maze(3, 3, wall_probability=1.0, seed=42)

        walkable = {
            (row, col)
            for row in range(3)
            for col in range(3)
            if not maze.get_cell((row, col)).is_wall
        }
        self.assertEqual(walkable, {(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)})
        self.assertEqual(rng.random.call_count, 4)
        self.assert_valid_path(maze, BreadthFirstSearch().search(maze).path)

    def test_solvability_and_unit_costs_across_sizes_seeds_probabilities(self) -> None:
        sizes = ((1, 1), (2, 2), (3, 5), (5, 3), (10, 10), (15, 20))
        seeds = (0, 1, 2, 42, 123, -1)
        probabilities = (0.0, 0.3, 0.6, 1.0)

        for rows, cols in sizes:
            for seed in seeds:
                for probability in probabilities:
                    with self.subTest(
                        size=(rows, cols), seed=seed, probability=probability
                    ):
                        maze = generate_maze(
                            rows, cols, wall_probability=probability, seed=seed
                        )
                        self.assertEqual((maze.rows, maze.cols), (rows, cols))
                        self.assertEqual(maze.start, (0, 0))
                        self.assertEqual(maze.goal, (rows - 1, cols - 1))
                        self.assertFalse(maze.get_cell(maze.start).is_wall)
                        self.assertFalse(maze.get_cell(maze.goal).is_wall)
                        for row in maze.grid:
                            for cell in row:
                                self.assertIsInstance(cell, Cell)
                                self.assertEqual(cell.cost, 1)

                        result = BreadthFirstSearch().search(maze)
                        self.assertTrue(result.found)
                        self.assert_valid_path(maze, result.path)
                        self.assertEqual(
                            result.statistics.path_length, len(result.path) - 1
                        )
                        self.assertEqual(
                            result.statistics.path_cost, len(result.path) - 1
                        )

    def test_small_rectangles_and_single_axis_mazes(self) -> None:
        sizes = ((1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 2), (1, 10), (10, 1))
        for rows, cols in sizes:
            with self.subTest(size=(rows, cols)):
                maze = generate_maze(rows, cols, wall_probability=1.0, seed=42)
                self.assertEqual((maze.rows, maze.cols), (rows, cols))
                self.assertTrue(BreadthFirstSearch().search(maze).found)
                if rows == 1 or cols == 1:
                    self.assertTrue(
                        all(not cell.is_wall for row in maze.grid for cell in row)
                    )

    def test_long_single_axis_mazes_are_generated_iteratively(self) -> None:
        for rows, cols in ((1, 1500), (1500, 1)):
            with self.subTest(size=(rows, cols)):
                maze = generate_maze(rows, cols, wall_probability=1.0, seed=42)
                self.assertTrue(
                    all(not cell.is_wall for row in maze.grid for cell in row)
                )
                self.assertEqual(len(BreadthFirstSearch().search(maze).path), 1500)

    def test_movement_and_wall_apis_work_on_generated_maze(self) -> None:
        maze = generate_maze(10, 10, wall_probability=1.0, seed=42)
        result = BreadthFirstSearch().search(maze)
        self.assert_valid_path(maze, result.path)

        for source, destination in zip(result.path, result.path[1:]):
            direction = (
                destination[0] - source[0],
                destination[1] - source[1],
            )
            self.assertEqual(maze.move(source, direction), destination)
            self.assertIs(
                maze.get_cell(destination),
                maze.grid[destination[0]][destination[1]],
            )

        walls = [
            (row, col)
            for row in range(maze.rows)
            for col in range(maze.cols)
            if maze.get_cell((row, col)).is_wall
        ]
        self.assertTrue(walls)
        for wall in walls:
            self.assertEqual(maze.get_neighbors(wall), [])

    def test_snapshot_and_json_round_trip_preserve_solvability(self) -> None:
        maze = generate_maze(10, 10, seed=42)
        saved = maze.snapshot()
        serialized = maze.to_json()
        position = (0, 1)
        maze.set_wall(position, not maze.get_cell(position).is_wall)
        self.assertNotEqual(maze.snapshot(), saved)

        maze.restore_snapshot(saved)
        self.assertEqual(maze.snapshot(), saved)
        self.assertEqual(maze.to_json(), serialized)

        restored = Maze.from_json(serialized)
        self.assertIsNot(restored, maze)
        self.assertEqual(restored.to_json(), serialized)
        self.assert_valid_path(restored, BreadthFirstSearch().search(restored).path)

    def test_all_search_algorithms_solve_generated_mazes(self) -> None:
        for rows, cols, probability, seed in (
            (1, 1, 1.0, 42),
            (8, 12, 0.6, 42),
            (9, 7, 1.0, -1),
        ):
            with self.subTest(size=(rows, cols), probability=probability, seed=seed):
                maze = generate_maze(
                    rows, cols, wall_probability=probability, seed=seed
                )
                results = {}
                for algorithm_type in ALGORITHMS:
                    result = algorithm_type().search(maze)
                    self.assertTrue(result.found, algorithm_type.__name__)
                    self.assert_valid_path(maze, result.path)
                    self.assertEqual(result.statistics.path_cost, len(result.path) - 1)
                    results[algorithm_type] = result

                shortest = results[BreadthFirstSearch].statistics.path_length
                self.assertEqual(
                    results[UniformCostSearch].statistics.path_cost, shortest
                )
                self.assertEqual(results[AStarSearch].statistics.path_cost, shortest)

    def test_generation_does_not_call_search_algorithms(self) -> None:
        with ExitStack() as stack:
            for algorithm_type in ALGORITHMS:
                stack.enter_context(
                    patch.object(
                        algorithm_type,
                        "search",
                        side_effect=AssertionError(
                            "generation called a search algorithm"
                        ),
                    )
                )
            maze = generate_maze(10, 10, wall_probability=1.0, seed=42)

        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (9, 9))


if __name__ == "__main__":
    unittest.main()
