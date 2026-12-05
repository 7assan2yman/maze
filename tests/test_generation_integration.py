"""End-to-end tests for generated mazes and the public search APIs."""

import random
import unittest

from maze.cell import Cell
from maze.coordinates import Coordinate
from maze.generation import generate_maze
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost
from maze.search.dfs import DepthFirstSearch
from maze.search.events import SearchEvent, SearchEventType
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch


SEEDS = (0, 1, 42, 123, -1)
ALGORITHMS = (
    ("BFS", BreadthFirstSearch),
    ("DFS", DepthFirstSearch),
    ("UCS", UniformCostSearch),
    ("Greedy", GreedyBestFirstSearch),
    ("A*", AStarSearch),
)


class TestGenerationIntegration(unittest.TestCase):
    def assert_maze_invariants(
        self, maze: Maze, rows: int, cols: int, max_cost: int
    ) -> None:
        self.assertIsInstance(maze, Maze)
        self.assertEqual((maze.rows, maze.cols), (rows, cols))
        self.assertEqual((maze.start, maze.goal), ((0, 0), (rows - 1, cols - 1)))
        self.assertEqual(len(maze.grid), rows)
        self.assertFalse(maze.get_cell(maze.start).is_wall)
        self.assertFalse(maze.get_cell(maze.goal).is_wall)
        self.assertEqual(maze.get_cell(maze.start).cost, 1)

        for row in range(rows):
            self.assertEqual(len(maze.grid[row]), cols)
            for col in range(cols):
                position = (row, col)
                cell = maze.get_cell(position)
                self.assertIsInstance(cell, Cell)
                self.assertIs(type(cell.cost), int)
                self.assertGreater(cell.cost, 0)
                neighbors = maze.get_neighbors(position)
                if cell.is_wall:
                    self.assertEqual(cell.cost, 1)
                    self.assertEqual(neighbors, [])
                else:
                    self.assertLessEqual(cell.cost, max_cost)
                    for neighbor in neighbors:
                        self.assertEqual(
                            abs(row - neighbor[0]) + abs(col - neighbor[1]), 1
                        )
                        self.assertFalse(maze.get_cell(neighbor).is_wall)

    def assert_search_result(self, maze: Maze, result: SearchResult) -> None:
        self.assertIsInstance(result, SearchResult)
        self.assertTrue(result.found)
        self.assertIsInstance(result.statistics, SearchStatistics)
        self.assertEqual(result.path[0], maze.start)
        self.assertEqual(result.path[-1], maze.goal)
        self.assertEqual(len(result.path), len(set(result.path)))
        for position in result.path:
            self.assertFalse(maze.get_cell(position).is_wall)
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))
            direction = (
                destination[0] - source[0],
                destination[1] - source[1],
            )
            self.assertEqual(maze.move(source, direction), destination)
            self.assertEqual(
                maze.get_movement_cost(source, destination),
                maze.get_cell(destination).cost,
            )
        self.assertEqual(result.statistics.path_length, len(result.path) - 1)
        self.assertEqual(
            result.statistics.path_cost, calculate_path_cost(maze, result.path)
        )
        self.assertEqual(
            result.statistics.path_cost,
            sum(maze.get_cell(position).cost for position in result.path[1:]),
        )

    def assert_event_contract(self, maze: Maze, result: SearchResult) -> None:
        self.assertTrue(result.events)
        self.assertEqual(
            result.events[0], SearchEvent(SearchEventType.DISCOVERED, maze.start)
        )
        discovered: set[Coordinate] = set()
        expanded: set[Coordinate] = set()
        goal_events = 0
        for index, event in enumerate(result.events):
            self.assertIsInstance(event, SearchEvent)
            self.assertFalse(maze.get_cell(event.position).is_wall)
            if event.event_type is SearchEventType.DISCOVERED:
                self.assertNotIn(event.position, discovered)
                discovered.add(event.position)
            elif event.event_type is SearchEventType.EXPANDED:
                self.assertIn(event.position, discovered)
                self.assertNotIn(event.position, expanded)
                self.assertNotEqual(event.position, maze.goal)
                expanded.add(event.position)
            elif event.event_type is SearchEventType.GOAL_FOUND:
                self.assertEqual(event.position, maze.goal)
                self.assertIn(maze.goal, discovered)
                self.assertEqual(index, len(result.events) - 1)
                goal_events += 1
            else:
                self.fail(f"unexpected event: {event}")
        self.assertEqual(goal_events, 1)
        self.assertEqual(result.statistics.nodes_discovered, len(discovered))
        self.assertEqual(result.statistics.nodes_expanded, len(expanded))

    def test_generated_maze_invariants_and_solvability(self) -> None:
        configurations = (
            (1, 1, 1.0, 1.0),
            (1, 10, 1.0, 0.5),
            (10, 1, 1.0, 0.5),
            (5, 5, 0.0, 0.0),
            (5, 5, 0.3, 0.3),
            (10, 10, 0.5, 0.5),
            (10, 15, 0.8, 0.7),
            (15, 15, 1.0, 1.0),
        )
        for rows, cols, wall_probability, weighted_probability in configurations:
            for seed in SEEDS:
                with self.subTest(
                    size=(rows, cols), walls=wall_probability,
                    weights=weighted_probability, seed=seed,
                ):
                    maze = generate_maze(
                        rows, cols, wall_probability=wall_probability,
                        weighted_probability=weighted_probability,
                        max_cost=9, seed=seed,
                    )
                    self.assert_maze_invariants(maze, rows, cols, 9)
                    self.assert_search_result(maze, BreadthFirstSearch().search(maze))

    def test_all_five_algorithms_solve_generated_mazes(self) -> None:
        configurations = (
            (5, 5, 0.0, 0.0, 42),
            (10, 15, 0.8, 0.7, 123),
            (15, 15, 1.0, 1.0, -1),
        )
        for rows, cols, walls, weights, seed in configurations:
            maze = generate_maze(
                rows, cols, wall_probability=walls,
                weighted_probability=weights, seed=seed,
            )
            for name, algorithm_type in ALGORITHMS:
                with self.subTest(size=(rows, cols), algorithm=name, seed=seed):
                    self.assert_search_result(maze, algorithm_type().search(maze))

    def test_unweighted_optimality(self) -> None:
        for rows, cols, walls in (
            (5, 5, 0.0), (5, 10, 0.4), (10, 5, 0.8), (10, 10, 1.0)
        ):
            for seed in (0, 42, -1):
                with self.subTest(size=(rows, cols), walls=walls, seed=seed):
                    maze = generate_maze(
                        rows, cols, wall_probability=walls,
                        weighted_probability=0.0, seed=seed,
                    )
                    bfs = BreadthFirstSearch().search(maze)
                    ucs = UniformCostSearch().search(maze)
                    astar = AStarSearch().search(maze)
                    for result in (bfs, ucs, astar):
                        self.assert_search_result(maze, result)
                    self.assertEqual(
                        bfs.statistics.path_length, ucs.statistics.path_length
                    )
                    self.assertEqual(
                        ucs.statistics.path_cost, astar.statistics.path_cost
                    )
                    self.assertEqual(
                        bfs.statistics.path_length, astar.statistics.path_cost
                    )

    def test_weighted_optimality_across_fixed_seeds(self) -> None:
        for rows, cols, walls, weights, max_cost in (
            (10, 10, 0.3, 0.6, 9),
            (10, 15, 0.8, 0.7, 12),
        ):
            for seed in SEEDS:
                with self.subTest(size=(rows, cols), seed=seed):
                    maze = generate_maze(
                        rows, cols, wall_probability=walls,
                        weighted_probability=weights,
                        max_cost=max_cost, seed=seed,
                    )
                    self.assert_maze_invariants(maze, rows, cols, max_cost)
                    results = {}
                    for name, algorithm_type in ALGORITHMS:
                        result = algorithm_type().search(maze)
                        self.assert_search_result(maze, result)
                        results[name] = result
                    shortest = results["BFS"].statistics.path_length
                    optimal = results["UCS"].statistics.path_cost
                    self.assertEqual(optimal, results["A*"].statistics.path_cost)
                    for result in results.values():
                        self.assertLessEqual(
                            shortest, result.statistics.path_length
                        )
                        self.assertLessEqual(optimal, result.statistics.path_cost)

    def test_seed_reproduces_layouts_and_search_results(self) -> None:
        options = dict(
            wall_probability=0.3, weighted_probability=0.5,
            max_cost=9, seed=42,
        )
        first = generate_maze(10, 10, **options)
        generate_maze(
            10, 10, wall_probability=0.3,
            weighted_probability=0.5, max_cost=9, seed=123,
        )
        second = generate_maze(10, 10, **options)
        self.assertIsNot(first, second)
        self.assertEqual(first.to_json(), second.to_json())
        for name, algorithm_type in ALGORITHMS:
            with self.subTest(algorithm=name):
                first_result = algorithm_type().search(first)
                second_result = algorithm_type().search(second)
                self.assert_search_result(first, first_result)
                self.assert_search_result(second, second_result)
                self.assertEqual(first_result, second_result)

    def test_weighting_preserves_wall_layout(self) -> None:
        for seed in (0, 42, -1):
            with self.subTest(seed=seed):
                plain = generate_maze(
                    10, 10, wall_probability=0.4,
                    weighted_probability=0.0, seed=seed,
                )
                weighted = generate_maze(
                    10, 10, wall_probability=0.4,
                    weighted_probability=1.0, max_cost=9, seed=seed,
                )
                other_max = generate_maze(
                    10, 10, wall_probability=0.4,
                    weighted_probability=0.5, max_cost=2, seed=seed,
                )
                wall_maps = [
                    tuple(cell.is_wall for row in maze.grid for cell in row)
                    for maze in (plain, weighted, other_max)
                ]
                self.assertEqual(wall_maps[0], wall_maps[1])
                self.assertEqual(wall_maps[0], wall_maps[2])
                self.assertEqual(plain.get_cell(plain.goal).cost, 1)
                self.assertGreater(weighted.get_cell(weighted.goal).cost, 1)

    def test_maximum_wall_density_preserves_weighted_route(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=1.0,
            weighted_probability=1.0, max_cost=9, seed=42,
        )
        self.assert_maze_invariants(maze, 10, 10, 9)
        for row in range(maze.rows):
            for col in range(maze.cols):
                position = (row, col)
                cell = maze.get_cell(position)
                if position != maze.start and not cell.is_wall:
                    self.assertGreater(cell.cost, 1)
        for algorithm_type in (
            BreadthFirstSearch, UniformCostSearch, AStarSearch
        ):
            with self.subTest(algorithm=algorithm_type.__name__):
                self.assert_search_result(maze, algorithm_type().search(maze))

    def test_probability_boundaries(self) -> None:
        for walls, weights in (
            (0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)
        ):
            with self.subTest(walls=walls, weights=weights):
                maze = generate_maze(
                    5, 5, wall_probability=walls,
                    weighted_probability=weights, max_cost=2, seed=42,
                )
                result = BreadthFirstSearch().search(maze)
                self.assert_search_result(maze, result)
                for row in range(maze.rows):
                    for col in range(maze.cols):
                        position = (row, col)
                        cell = maze.get_cell(position)
                        if walls == 0.0:
                            self.assertFalse(cell.is_wall)
                        if weights == 0.0 or cell.is_wall:
                            self.assertEqual(cell.cost, 1)
                        elif position != maze.start:
                            self.assertEqual(cell.cost, 2)
                if walls == 0.0 and weights == 1.0:
                    self.assertEqual(
                        result.statistics.path_cost,
                        2 * result.statistics.path_length,
                    )

    def test_small_and_rectangular_mazes(self) -> None:
        sizes = (
            (1, 1), (1, 2), (2, 1), (2, 2),
            (2, 3), (3, 2), (5, 10), (10, 5),
        )
        for rows, cols in sizes:
            with self.subTest(size=(rows, cols)):
                maze = generate_maze(
                    rows, cols, wall_probability=1.0,
                    weighted_probability=1.0, max_cost=9, seed=42,
                )
                self.assert_maze_invariants(maze, rows, cols, 9)
                if rows == 1 or cols == 1:
                    self.assertTrue(
                        all(not cell.is_wall for row in maze.grid for cell in row)
                    )
                for name, algorithm_type in ALGORITHMS:
                    result = algorithm_type().search(maze)
                    self.assert_search_result(maze, result)
                    if rows == cols == 1:
                        self.assertEqual(result.statistics.path_length, 0)
                        self.assertEqual(result.statistics.path_cost, 0)

    def test_json_round_trip_preserves_search_results(self) -> None:
        original = generate_maze(
            10, 10, wall_probability=0.4,
            weighted_probability=0.5, max_cost=9, seed=42,
        )
        restored = Maze.from_json(original.to_json())
        self.assertIsNot(restored, original)
        self.assertEqual(restored.to_json(), original.to_json())
        self.assertEqual(
            (restored.rows, restored.cols), (original.rows, original.cols)
        )
        self.assertEqual(
            (restored.start, restored.goal), (original.start, original.goal)
        )
        self.assertEqual(restored.snapshot(), original.snapshot())
        self.assert_maze_invariants(restored, 10, 10, 9)
        for name, algorithm_type in ALGORITHMS:
            with self.subTest(algorithm=name):
                first_result = algorithm_type().search(original)
                restored_result = algorithm_type().search(restored)
                self.assert_search_result(restored, restored_result)
                self.assertEqual(first_result, restored_result)

    def test_snapshot_restore_preserves_search_results(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=0.4,
            weighted_probability=0.5, max_cost=9, seed=42,
        )
        snapshot = maze.snapshot()
        serialized = maze.to_json()
        endpoints = (maze.start, maze.goal)
        algorithms = (BreadthFirstSearch, UniformCostSearch, AStarSearch)
        before = {algorithm: algorithm().search(maze) for algorithm in algorithms}
        position = (0, 1)
        original_cell = maze.get_cell(position)
        maze.set_wall(position, not original_cell.is_wall)
        maze.set_cost(position, 2 if original_cell.cost != 2 else 3)
        self.assertNotEqual(maze.snapshot(), snapshot)

        maze.restore_snapshot(snapshot)
        self.assertEqual(maze.snapshot(), snapshot)
        self.assertEqual(maze.get_cell(position), original_cell)
        self.assertEqual(maze.to_json(), serialized)
        self.assertEqual((maze.start, maze.goal), endpoints)
        for algorithm in algorithms:
            with self.subTest(algorithm=algorithm.__name__):
                result = algorithm().search(maze)
                self.assert_search_result(maze, result)
                self.assertEqual(result, before[algorithm])

    def test_searches_do_not_mutate_generated_maze(self) -> None:
        maze = generate_maze(
            10, 15, wall_probability=0.5,
            weighted_probability=0.7, max_cost=9, seed=42,
        )
        serialized = maze.to_json()
        snapshot = maze.snapshot()
        endpoints = (maze.start, maze.goal)
        for name, algorithm_type in ALGORITHMS:
            with self.subTest(algorithm=name):
                self.assert_search_result(maze, algorithm_type().search(maze))
                self.assertEqual(maze.to_json(), serialized)
                self.assertEqual(maze.snapshot(), snapshot)
                self.assertEqual((maze.start, maze.goal), endpoints)

    def test_generated_instances_are_independent(self) -> None:
        options = dict(
            wall_probability=0.4, weighted_probability=1.0,
            max_cost=9, seed=42,
        )
        first = generate_maze(10, 10, **options)
        second = generate_maze(10, 10, **options)
        self.assertIsNot(first.grid, second.grid)
        for first_row, second_row in zip(first.grid, second.grid):
            self.assertIsNot(first_row, second_row)
        serialized = second.to_json()
        before = {
            name: algorithm_type().search(second)
            for name, algorithm_type in ALGORITHMS
        }

        position = (0, 1)
        first.set_wall(position, not first.get_cell(position).is_wall)
        first.set_cost(first.goal, 1)
        self.assertNotEqual(first.to_json(), serialized)
        self.assertEqual(second.to_json(), serialized)
        for name, algorithm_type in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm_type().search(second)
                self.assert_search_result(second, result)
                self.assertEqual(result, before[name])

    def test_generation_preserves_global_random_state(self) -> None:
        before = random.getstate()
        first = generate_maze(
            10, 10, wall_probability=0.3,
            weighted_probability=0.5, max_cost=9, seed=42,
        )
        generate_maze(
            10, 10, wall_probability=0.3,
            weighted_probability=0.5, max_cost=9, seed=123,
        )
        second = generate_maze(
            10, 10, wall_probability=0.3,
            weighted_probability=0.5, max_cost=9, seed=42,
        )
        self.assertEqual(random.getstate(), before)
        self.assertEqual(first.to_json(), second.to_json())

    def test_search_events_and_statistics(self) -> None:
        for walls, weights, seed in (
            (0.0, 0.0, 42), (0.4, 0.6, 123), (1.0, 1.0, -1)
        ):
            maze = generate_maze(
                8, 8, wall_probability=walls,
                weighted_probability=weights, seed=seed,
            )
            for name, algorithm_type in ALGORITHMS:
                with self.subTest(
                    walls=walls, weights=weights, seed=seed, algorithm=name
                ):
                    result = algorithm_type().search(maze)
                    self.assert_search_result(maze, result)
                    self.assert_event_contract(maze, result)

    def test_timing_integration(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=0.4,
            weighted_probability=0.6, max_cost=9, seed=42,
        )
        before = maze.to_json()
        for name, algorithm_type in ALGORITHMS:
            with self.subTest(algorithm=name):
                result, elapsed = measure_search_execution(
                    algorithm_type(), maze
                )
                self.assert_search_result(maze, result)
                self.assertIsInstance(elapsed, (int, float))
                self.assertGreaterEqual(elapsed, 0)
                self.assertEqual(result, algorithm_type().search(maze))
                self.assertEqual(maze.to_json(), before)


if __name__ == "__main__":
    unittest.main()
