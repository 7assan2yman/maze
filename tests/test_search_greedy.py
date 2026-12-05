import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch


class TestGreedyBestFirstSearch(unittest.TestCase):
    def assert_legal_path(self, maze: Maze, result: SearchResult) -> None:
        self.assertTrue(result.found)
        self.assertEqual(result.path[0], maze.start)
        self.assertEqual(result.path[-1], maze.goal)
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))

    def test_default_two_by_two_has_exact_path_events_and_statistics(self) -> None:
        result = GreedyBestFirstSearch().search(Maze(2, 2))

        self.assertEqual(
            result,
            SearchResult(
                found=True,
                path=((0, 0), (0, 1), (1, 1)),
                statistics=SearchStatistics(4, 2, 2, 2),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 0)),
                    SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                    SearchEvent(SearchEventType.GOAL_FOUND, (1, 1)),
                ),
            ),
        )

    def test_open_rectangular_row_and_column_mazes(self) -> None:
        cases = (
            (3, 4, ((0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3))),
            (1, 5, tuple((0, column) for column in range(5))),
            (5, 1, tuple((row, 0) for row in range(5))),
        )
        algorithm: SearchAlgorithm = GreedyBestFirstSearch()

        for rows, cols, expected_path in cases:
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                result = algorithm.search(maze)

                self.assertIsInstance(result, SearchResult)
                self.assert_legal_path(maze, result)
                self.assertEqual(result.path, expected_path)
                self.assertEqual(result.statistics.path_length, len(expected_path) - 1)
                self.assertEqual(result.statistics.path_cost, len(expected_path) - 1)

        self.assertNotIn(SearchAlgorithm, GreedyBestFirstSearch.__mro__)

    def test_walls_require_a_legal_detour(self) -> None:
        maze = Maze(3, 4)
        maze.set_endpoints((0, 0), (0, 3))
        maze.set_wall((0, 1))

        result = GreedyBestFirstSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2), (0, 3)),
        )
        self.assertEqual(result.statistics.path_cost, 5)

    def test_relocated_endpoints_use_up_before_right_on_equal_heuristic(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (0, 2))

        result = GreedyBestFirstSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(result.path, ((1, 1), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)

    def test_weighted_maze_prefers_heuristic_over_movement_cost(self) -> None:
        unweighted = Maze(2, 3)
        unweighted.set_endpoints((0, 0), (0, 2))
        weighted = Maze.from_json(unweighted.to_json())
        weighted.set_cost((0, 1), 9)

        baseline = GreedyBestFirstSearch().search(unweighted)
        result = GreedyBestFirstSearch().search(weighted)
        optimal = UniformCostSearch().search(weighted)

        self.assert_legal_path(weighted, result)
        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)
        self.assertEqual(result.statistics.path_cost, 10)
        self.assertEqual(
            result.statistics.path_cost,
            calculate_path_cost(weighted, result.path),
        )
        self.assertEqual(result.path, baseline.path)
        self.assertEqual(result.events, baseline.events)
        self.assertEqual(optimal.statistics.path_cost, 4)
        self.assertGreater(result.statistics.path_cost, optimal.statistics.path_cost)
        self.assertLess(
            result.events.index(SearchEvent(SearchEventType.EXPANDED, (0, 1))),
            result.events.index(SearchEvent(SearchEventType.GOAL_FOUND, (0, 2))),
        )

    def test_weighted_start_is_ignored_and_goal_is_charged(self) -> None:
        maze = Maze(1, 3)
        maze.set_cost(maze.start, 9)
        maze.set_cost((0, 1), 4)
        maze.set_cost(maze.goal, 7)

        result = GreedyBestFirstSearch().search(maze)

        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)
        self.assertEqual(result.statistics.path_cost, 11)

    def test_equal_heuristics_use_insertion_order_over_coordinates(self) -> None:
        maze = Maze(4, 3)
        maze.set_endpoints((1, 1), (3, 1))
        for wall in ((2, 1), (3, 0), (3, 2)):
            maze.set_wall(wall)
        algorithm = GreedyBestFirstSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)

        self.assertFalse(first.found)
        self.assertEqual(first, second)
        self.assertEqual(
            first.events[:5],
            (
                SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                SearchEvent(SearchEventType.EXPANDED, (1, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 2)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
            ),
        )
        self.assertLess(
            first.events.index(SearchEvent(SearchEventType.EXPANDED, (1, 2))),
            first.events.index(SearchEvent(SearchEventType.EXPANDED, (1, 0))),
        )

    def test_unreachable_goals_keep_exploration_counts(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_wall((1, 0))

        result = GreedyBestFirstSearch().search(maze)

        self.assertEqual(
            result,
            SearchResult(
                found=False,
                statistics=SearchStatistics(1, 1, None, None),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, maze.start),
                    SearchEvent(SearchEventType.EXPANDED, maze.start),
                ),
            ),
        )

    def test_identical_start_and_goal_never_expand_or_charge_start(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                maze.set_cost(maze.start, 9)
                result = GreedyBestFirstSearch().search(maze)

                self.assertEqual(
                    result,
                    SearchResult(
                        found=True,
                        path=(maze.start,),
                        statistics=SearchStatistics(1, 0, 0, 0),
                        events=(
                            SearchEvent(SearchEventType.DISCOVERED, maze.start),
                            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
                        ),
                    ),
                )

    def test_event_counts_match_statistics(self) -> None:
        weighted = Maze(2, 3)
        weighted.set_endpoints((0, 0), (0, 2))
        weighted.set_cost((0, 1), 9)
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))

        for maze in (Maze(1, 1), weighted, unreachable):
            with self.subTest(dimensions=(maze.rows, maze.cols), goal=maze.goal):
                result = GreedyBestFirstSearch().search(maze)
                discovered = [
                    event.position
                    for event in result.events
                    if event.event_type is SearchEventType.DISCOVERED
                ]
                expanded = [
                    event.position
                    for event in result.events
                    if event.event_type is SearchEventType.EXPANDED
                ]

                self.assertEqual(result.events[0].position, maze.start)
                self.assertEqual(len(discovered), len(set(discovered)))
                self.assertEqual(len(expanded), len(set(expanded)))
                self.assertEqual(len(discovered), result.statistics.nodes_discovered)
                self.assertEqual(len(expanded), result.statistics.nodes_expanded)
                if result.found:
                    self.assertIn(maze.goal, discovered)
                    self.assertNotIn(maze.goal, expanded)
                    self.assertEqual(
                        result.events[-1],
                        SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
                    )
                    self.assertEqual(
                        result.statistics.path_length, len(result.path) - 1
                    )
                    self.assertEqual(
                        result.statistics.path_cost,
                        calculate_path_cost(maze, result.path),
                    )
                else:
                    self.assertNotIn(maze.goal, discovered)
                    self.assertEqual(result.path, ())
                    self.assertIsNone(result.statistics.path_length)
                    self.assertIsNone(result.statistics.path_cost)

    def test_invalid_input_propagates_endpoint_validation_errors(self) -> None:
        algorithm = GreedyBestFirstSearch()
        for value in (None, "maze", 123):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    algorithm.search(value)

        for endpoint in ("start", "goal"):
            with self.subTest(wall=endpoint):
                maze = Maze(3, 3)
                row, column = getattr(maze, endpoint)
                maze.grid[row][column] = Cell(is_wall=True)
                with self.assertRaisesRegex(
                    ValueError, f"^{endpoint} position cannot be a wall$"
                ):
                    algorithm.search(maze)

            with self.subTest(out_of_bounds=endpoint):
                maze = Maze(3, 3)
                setattr(maze, f"_{endpoint}", (3, 0))
                with self.assertRaises(IndexError):
                    algorithm.search(maze)

    def test_repeated_searches_instances_and_mazes_are_independent(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 5)
        grid = maze.grid
        rows = tuple(maze.grid)
        before = (maze.snapshot(), maze.start, maze.goal)
        algorithm = GreedyBestFirstSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)
        third = GreedyBestFirstSearch().search(maze)
        other = Maze(1, 3)
        other_result = algorithm.search(other)

        self.assertEqual(first, second)
        self.assertEqual(first, third)
        self.assertEqual(other_result, GreedyBestFirstSearch().search(other))
        self.assertNotEqual(first.path, other_result.path)
        self.assertEqual(vars(algorithm), {})
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_search_after_reset_uses_current_costs(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        algorithm = GreedyBestFirstSearch()

        before = algorithm.search(maze)
        maze.reset()
        after = algorithm.search(maze)

        self.assertEqual(before.path, after.path)
        self.assertEqual(before.events, after.events)
        self.assertEqual(before.statistics.path_cost, 10)
        self.assertEqual(after.statistics.path_cost, 2)
        self.assertEqual((maze.start, maze.goal), ((0, 0), (0, 2)))

    def test_json_restored_maze_integrates_with_timing_and_models(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 1), (1, 2))
        maze.set_wall((1, 1))
        maze.set_cost(maze.start, 7)
        maze.set_cost(maze.goal, 5)
        restored = Maze.from_json(maze.to_json())
        before = restored.snapshot()

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[10.0, 10.25],
        ):
            result, elapsed = measure_search_execution(
                GreedyBestFirstSearch(), restored
            )

        self.assertEqual(elapsed, 0.25)
        self.assertEqual(result.path, ((0, 1), (0, 2), (1, 2)))
        self.assertEqual(result.statistics.path_cost, 6)
        self.assertIsInstance(result.statistics, SearchStatistics)
        self.assertIsInstance(result.events, tuple)
        self.assertTrue(all(isinstance(event, SearchEvent) for event in result.events))
        with self.assertRaises(FrozenInstanceError):
            result.events[0].position = (1, 0)
        self.assertEqual(restored.snapshot(), before)

    def test_long_corridor_is_solved_iteratively(self) -> None:
        maze = Maze(1, 1500)

        result = GreedyBestFirstSearch().search(maze)

        self.assertTrue(result.found)
        self.assertEqual(len(result.path), 1500)
        self.assertEqual(result.path, tuple((0, column) for column in range(1500)))
        self.assertEqual(result.statistics, SearchStatistics(1500, 1499, 1499, 1499))


if __name__ == "__main__":
    unittest.main()
