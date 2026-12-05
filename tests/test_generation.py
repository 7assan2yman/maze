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
from maze.search.cost import calculate_path_cost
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

    def assert_valid_weighted_path(
        self, maze: Maze, path: tuple[tuple[int, int], ...]
    ) -> int:
        self.assertTrue(path)
        self.assertEqual(path[0], maze.start)
        self.assertEqual(path[-1], maze.goal)
        for source, destination in zip(path, path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))
            self.assertEqual(
                maze.get_movement_cost(source, destination),
                maze.get_cell(destination).cost,
            )
        expected_cost = sum(maze.get_cell(position).cost for position in path[1:])
        self.assertEqual(calculate_path_cost(maze, path), expected_cost)
        return expected_cost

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
            weighted = generate_maze(
                10, 10, wall_probability=1.0,
                weighted_probability=1.0, seed=42,
            )

        self.assertEqual(maze.start, (0, 0))
        self.assertEqual(maze.goal, (9, 9))
        self.assertEqual(weighted.goal, (9, 9))

    def test_default_weighting_preserves_unweighted_generation(self) -> None:
        default = generate_maze(10, 10, wall_probability=0.4, seed=42)
        explicit_zero = generate_maze(
            10, 10,
            wall_probability=0.4,
            weighted_probability=0.0,
            max_cost=2,
            seed=42,
        )

        self.assertEqual(default.to_json(), explicit_zero.to_json())
        self.assertTrue(all(cell.cost == 1 for row in default.grid for cell in row))

    def test_weighted_probability_validation(self) -> None:
        for probability in (0, 0.0, 0.3, 1, 1.0):
            with self.subTest(valid=probability):
                maze = generate_maze(
                    2, 3, wall_probability=0.0,
                    weighted_probability=probability, max_cost=2, seed=42,
                )
                self.assertEqual(maze.get_cell(maze.start).cost, 1)

        for probability in (True, False, None, "0.3", [], {}, 0.3 + 0j):
            with self.subTest(invalid_type=probability):
                with self.assertRaises(TypeError):
                    generate_maze(2, 2, weighted_probability=probability)

        for probability in (-0.1, 1.1, float("nan"), float("inf"), -float("inf")):
            with self.subTest(invalid_value=probability):
                with self.assertRaises(ValueError):
                    generate_maze(2, 2, weighted_probability=probability)

    def test_max_cost_validation_even_without_weighting(self) -> None:
        for max_cost in (2, 5, 9, 100):
            with self.subTest(valid=max_cost):
                maze = generate_maze(
                    2, 3, wall_probability=0.0,
                    weighted_probability=1.0, max_cost=max_cost, seed=42,
                )
                self.assertEqual(maze.get_cell(maze.start).cost, 1)
                for row in range(maze.rows):
                    for col in range(maze.cols):
                        position = (row, col)
                        if position != maze.start:
                            self.assertTrue(
                                2 <= maze.get_cell(position).cost <= max_cost
                            )

        for max_cost in (2.5, True, False, None, "9", [], {}):
            with self.subTest(invalid_type=max_cost):
                with self.assertRaises(TypeError):
                    generate_maze(2, 2, weighted_probability=0.0, max_cost=max_cost)

        for max_cost in (0, 1, -1):
            with self.subTest(invalid_value=max_cost):
                with self.assertRaises(ValueError):
                    generate_maze(2, 2, weighted_probability=0.0, max_cost=max_cost)

    def test_weighted_selection_uses_probability_and_cost_range(self) -> None:
        with patch("maze.generation.Random") as random_type:
            rng = random_type.return_value
            rng.choice.side_effect = lambda neighbors: neighbors[0]
            rng.random.side_effect = (0.1, 0.3)
            rng.randint.return_value = 9

            maze = generate_maze(
                1, 3, wall_probability=0.0,
                weighted_probability=0.3, max_cost=9, seed=42,
            )

        random_type.assert_called_once_with(42)
        self.assertEqual(rng.random.call_count, 2)
        rng.randint.assert_called_once_with(2, 9)
        self.assertEqual([cell.cost for cell in maze.grid[0]], [1, 9, 1])

    def test_probability_one_with_max_cost_two_weights_all_nonstart_cells(self) -> None:
        maze = generate_maze(
            5, 5, wall_probability=0.0,
            weighted_probability=1.0, max_cost=2, seed=42,
        )

        for row in range(maze.rows):
            for col in range(maze.cols):
                position = (row, col)
                cell = maze.get_cell(position)
                self.assertFalse(cell.is_wall)
                self.assertEqual(cell.cost, 1 if position == maze.start else 2)

        result = BreadthFirstSearch().search(maze)
        self.assertTrue(result.found)
        self.assertEqual(result.statistics.path_cost, 2 * (len(result.path) - 1))

    def test_full_weighting_preserves_wall_costs_and_bounds(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=1.0,
            weighted_probability=1.0, max_cost=9, seed=42,
        )
        wall_count = 0
        weighted_count = 0

        for row in range(maze.rows):
            for col in range(maze.cols):
                position = (row, col)
                cell = maze.get_cell(position)
                if position == maze.start:
                    self.assertEqual(cell.cost, 1)
                elif cell.is_wall:
                    self.assertEqual(cell.cost, 1)
                    wall_count += 1
                else:
                    self.assertTrue(2 <= cell.cost <= 9)
                    weighted_count += 1

        self.assertGreater(wall_count, 0)
        self.assertGreater(weighted_count, 0)
        self.assertTrue(BreadthFirstSearch().search(maze).found)

    def test_weighted_small_and_single_axis_mazes(self) -> None:
        sizes = ((1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 2), (1, 10), (10, 1))
        for rows, cols in sizes:
            with self.subTest(size=(rows, cols)):
                maze = generate_maze(
                    rows, cols, wall_probability=1.0,
                    weighted_probability=1.0, max_cost=9, seed=42,
                )
                self.assertEqual(maze.get_cell(maze.start).cost, 1)
                for row in range(rows):
                    for col in range(cols):
                        position = (row, col)
                        cell = maze.get_cell(position)
                        if position == maze.start or cell.is_wall:
                            self.assertEqual(cell.cost, 1)
                        else:
                            self.assertTrue(2 <= cell.cost <= 9)

                result = BreadthFirstSearch().search(maze)
                self.assertTrue(result.found)
                self.assert_valid_weighted_path(maze, result.path)
                if rows == 1 or cols == 1:
                    self.assertTrue(
                        all(not cell.is_wall for row in maze.grid for cell in row)
                    )
                if maze.goal != maze.start:
                    self.assertGreater(maze.get_cell(maze.goal).cost, 1)
                else:
                    self.assertEqual(result.statistics.path_cost, 0)

    def test_weighted_seed_reproducibility_after_unrelated_randomness(self) -> None:
        original_state = random.getstate()
        try:
            first = generate_maze(
                10, 10, wall_probability=0.3,
                weighted_probability=0.4, max_cost=9, seed=42,
            )
            generate_maze(7, 9, weighted_probability=0.8, seed=-1)
            random.random()
            after_unrelated = random.getstate()
            second = generate_maze(
                10, 10, wall_probability=0.3,
                weighted_probability=0.4, max_cost=9, seed=42,
            )

            self.assertEqual(first.to_json(), second.to_json())
            self.assertIsNot(first.grid, second.grid)
            self.assertEqual(random.getstate(), after_unrelated)
        finally:
            random.setstate(original_state)

    def test_weighted_generation_does_not_change_global_random_state(self) -> None:
        before = random.getstate()

        generate_maze(8, 8, weighted_probability=0.7, seed=42)
        generate_maze(8, 8, weighted_probability=0.7)

        self.assertEqual(random.getstate(), before)

    def test_wall_layout_is_independent_of_weights_and_max_cost(self) -> None:
        weight_settings = ((0.0, 9), (0.7, 9), (1.0, 2))
        for wall_probability in (0.0, 0.3, 0.6, 1.0):
            for seed in (0, 42, -1):
                with self.subTest(wall_probability=wall_probability, seed=seed):
                    layouts = [
                        generate_maze(
                            10, 10, wall_probability=wall_probability,
                            weighted_probability=weighted_probability,
                            max_cost=max_cost, seed=seed,
                        )
                        for weighted_probability, max_cost in weight_settings
                    ]
                    wall_maps = [
                        tuple(cell.is_wall for row in maze.grid for cell in row)
                        for maze in layouts
                    ]
                    self.assertEqual(wall_maps[0], wall_maps[1])
                    self.assertEqual(wall_maps[0], wall_maps[2])

    def test_weighted_snapshot_and_json_round_trip(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=0.4,
            weighted_probability=1.0, max_cost=9, seed=42,
        )
        saved = maze.snapshot()
        serialized = maze.to_json()
        self.assertGreater(maze.get_cell(maze.goal).cost, 1)

        maze.set_cost(maze.goal, 1)
        self.assertNotEqual(maze.snapshot(), saved)
        maze.restore_snapshot(saved)

        self.assertEqual(maze.snapshot(), saved)
        self.assertEqual(maze.to_json(), serialized)
        restored = Maze.from_json(serialized)
        self.assertIsNot(restored, maze)
        self.assertEqual((restored.rows, restored.cols), (10, 10))
        self.assertEqual((restored.start, restored.goal), (maze.start, maze.goal))
        self.assertEqual(restored.snapshot(), saved)
        self.assertEqual(restored.to_json(), serialized)
        self.assertTrue(BreadthFirstSearch().search(restored).found)
        self.assertEqual(
            UniformCostSearch().search(restored).statistics.path_cost,
            UniformCostSearch().search(maze).statistics.path_cost,
        )

    def test_generated_weights_follow_destination_cost_semantics(self) -> None:
        short = generate_maze(
            1, 2, wall_probability=1.0,
            weighted_probability=1.0, max_cost=2, seed=42,
        )
        self.assertEqual(short.get_cell(short.start).cost, 1)
        self.assertEqual(short.get_cell(short.goal).cost, 2)
        self.assertEqual(short.get_movement_cost(short.start, short.goal), 2)
        self.assertEqual(calculate_path_cost(short, (short.start,)), 0)
        self.assertEqual(calculate_path_cost(short, (short.start, short.goal)), 2)
        self.assertEqual(BreadthFirstSearch().search(short).statistics.path_cost, 2)

        maze = generate_maze(
            5, 5, wall_probability=0.2,
            weighted_probability=1.0, max_cost=9, seed=42,
        )
        for row in range(maze.rows):
            for col in range(maze.cols):
                source = (row, col)
                for destination in maze.get_neighbors(source):
                    self.assertEqual(
                        maze.get_movement_cost(source, destination),
                        maze.get_cell(destination).cost,
                    )

    def test_weighted_mazes_remain_solvable_across_parameters(self) -> None:
        for rows, cols in ((1, 1), (3, 5), (5, 3), (10, 10)):
            for seed in (0, 42, -1):
                for wall_probability in (0.0, 0.3, 1.0):
                    for weighted_probability in (0.3, 1.0):
                        with self.subTest(
                            size=(rows, cols), seed=seed,
                            wall_probability=wall_probability,
                            weighted_probability=weighted_probability,
                        ):
                            maze = generate_maze(
                                rows, cols, wall_probability=wall_probability,
                                weighted_probability=weighted_probability,
                                max_cost=9, seed=seed,
                            )
                            self.assertEqual(maze.get_cell(maze.start).cost, 1)
                            for row in maze.grid:
                                for cell in row:
                                    self.assertIs(type(cell.cost), int)
                                    self.assertTrue(1 <= cell.cost <= 9)
                                    if cell.is_wall:
                                        self.assertEqual(cell.cost, 1)

                            bfs = BreadthFirstSearch().search(maze)
                            ucs = UniformCostSearch().search(maze)
                            astar = AStarSearch().search(maze)
                            for result in (bfs, ucs, astar):
                                self.assertTrue(result.found)
                                expected = self.assert_valid_weighted_path(
                                    maze, result.path
                                )
                                self.assertEqual(result.statistics.path_cost, expected)
                            self.assertEqual(
                                ucs.statistics.path_cost,
                                astar.statistics.path_cost,
                            )

    def test_all_search_algorithms_solve_weighted_mazes(self) -> None:
        cases = (
            (1, 1, 1.0, 1.0, 2, 42),
            (5, 7, 0.3, 0.7, 9, 42),
            (8, 10, 1.0, 1.0, 9, -1),
            (6, 4, 0.0, 0.3, 100, 123),
        )
        for rows, cols, wall_probability, weighted_probability, max_cost, seed in cases:
            with self.subTest(size=(rows, cols), seed=seed):
                maze = generate_maze(
                    rows, cols, wall_probability=wall_probability,
                    weighted_probability=weighted_probability,
                    max_cost=max_cost, seed=seed,
                )
                results = {}
                for algorithm_type in ALGORITHMS:
                    result = algorithm_type().search(maze)
                    self.assertTrue(result.found, algorithm_type.__name__)
                    expected_cost = self.assert_valid_weighted_path(maze, result.path)
                    self.assertEqual(
                        result.statistics.path_length, len(result.path) - 1
                    )
                    self.assertEqual(result.statistics.path_cost, expected_cost)
                    results[algorithm_type] = result

                bfs_length = results[BreadthFirstSearch].statistics.path_length
                optimal_cost = results[UniformCostSearch].statistics.path_cost
                self.assertEqual(
                    results[AStarSearch].statistics.path_cost, optimal_cost
                )
                for result in results.values():
                    self.assertLessEqual(bfs_length, result.statistics.path_length)
                    self.assertLessEqual(optimal_cost, result.statistics.path_cost)


if __name__ == "__main__":
    unittest.main()
