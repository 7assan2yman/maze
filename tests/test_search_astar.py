import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.maze import Maze
from maze.search.astar import AStarSearch
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.greedy import GreedyBestFirstSearch
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch


class TestAStarSearch(unittest.TestCase):
    def assert_legal_path(self, maze: Maze, result: SearchResult) -> None:
        self.assertTrue(result.found)
        self.assertEqual(result.path[0], maze.start)
        self.assertEqual(result.path[-1], maze.goal)
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))

    def test_wrapper_configures_shared_engine_with_g_plus_h_and_relaxation(self) -> None:
        maze = Maze(2, 2)
        expected = SearchResult(found=False)
        algorithm: SearchAlgorithm = AStarSearch()

        with patch(
            "maze.search.astar._best_first_search", return_value=expected
        ) as engine:
            result = algorithm.search(maze)

        self.assertIs(result, expected)
        engine.assert_called_once()
        self.assertEqual(engine.call_args.args, (maze,))
        self.assertIs(engine.call_args.kwargs["relax"], True)
        priority = engine.call_args.kwargs["priority"]
        self.assertEqual(priority(7, 4), 11)
        self.assertEqual(priority(2, 9), 11)
        self.assertNotIn(SearchAlgorithm, AStarSearch.__mro__)
        self.assertEqual(vars(algorithm), {})

    def test_two_by_two_has_exact_path_events_and_statistics(self) -> None:
        result = AStarSearch().search(Maze(2, 2))

        # Down enters the heap before the goal; both then have f = 2.
        self.assertEqual(
            result,
            SearchResult(
                found=True,
                path=((0, 0), (0, 1), (1, 1)),
                statistics=SearchStatistics(4, 3, 2, 2),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 0)),
                    SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                    SearchEvent(SearchEventType.EXPANDED, (1, 0)),
                    SearchEvent(SearchEventType.GOAL_FOUND, (1, 1)),
                ),
            ),
        )

    def test_weighted_maze_finds_longer_cheaper_path(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)

        result = AStarSearch().search(maze)
        greedy = GreedyBestFirstSearch().search(maze)
        ucs = UniformCostSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2)),
        )
        self.assertEqual(result.statistics, SearchStatistics(6, 4, 4, 4))
        self.assertEqual(calculate_path_cost(maze, result.path), 4)
        self.assertEqual(ucs.statistics.path_cost, 4)
        self.assertEqual(greedy.statistics.path_cost, 10)
        self.assertEqual(greedy.statistics.path_length, 2)

    def test_matches_ucs_optimal_cost_on_several_mazes(self) -> None:
        weighted = Maze(3, 3)
        weighted.set_wall((1, 1))
        weighted.set_cost((0, 1), 6)
        weighted.set_cost((2, 1), 3)
        high_goal = Maze(1, 3)
        high_goal.set_cost(high_goal.goal, 10**30)
        relocated = Maze(3, 3)
        relocated.set_endpoints((2, 2), (0, 0))
        relocated.set_cost((1, 2), 7)

        for maze, expected_cost in (
            (Maze(2, 2), 2),
            (weighted, 6),
            (high_goal, 10**30 + 1),
            (relocated, 4),
        ):
            with self.subTest(dimensions=(maze.rows, maze.cols), cost=expected_cost):
                astar = AStarSearch().search(maze)
                ucs = UniformCostSearch().search(maze)

                self.assertEqual(astar.found, ucs.found)
                self.assert_legal_path(maze, astar)
                self.assertEqual(astar.statistics.path_cost, expected_cost)
                self.assertEqual(astar.statistics.path_cost, ucs.statistics.path_cost)
                self.assertEqual(
                    astar.statistics.path_cost,
                    calculate_path_cost(maze, astar.path),
                )

    def test_heuristic_expands_fewer_nodes_on_wide_open_maze(self) -> None:
        maze = Maze(5, 5)
        maze.set_endpoints((0, 0), (0, 4))

        astar = AStarSearch().search(maze)
        ucs = UniformCostSearch().search(maze)

        self.assertEqual(astar.path, tuple((0, column) for column in range(5)))
        self.assertEqual(astar.statistics.path_cost, 4)
        self.assertEqual(ucs.statistics.path_cost, 4)
        self.assertEqual(astar.statistics.nodes_expanded, 4)
        self.assertLess(
            astar.statistics.nodes_expanded, ucs.statistics.nodes_expanded
        )

    def test_wall_detour_initially_moves_away_from_goal(self) -> None:
        maze = Maze(3, 5)
        maze.set_endpoints((0, 0), (0, 4))
        maze.set_wall((0, 1))

        result = AStarSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(result.path[1], (1, 0))
        self.assertEqual(result.statistics.path_length, 6)
        self.assertEqual(result.statistics.path_cost, 6)
        self.assertEqual(UniformCostSearch().search(maze).statistics.path_cost, 6)
        self.assertNotIn((0, 1), result.path)

    def test_dead_end_is_expanded_but_excluded_from_solution(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 2))
        maze.set_wall((1, 1))

        result = AStarSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path, ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2))
        )
        self.assertIn(SearchEvent(SearchEventType.EXPANDED, (0, 1)), result.events)
        self.assertNotIn((0, 1), result.path)
        self.assertEqual(result.statistics.path_cost, 4)

    def test_rectangular_row_and_column_mazes(self) -> None:
        cases = ((3, 4), (1, 5), (5, 1))
        algorithm = AStarSearch()

        for rows, cols in cases:
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                result = algorithm.search(maze)

                self.assertIsInstance(result, SearchResult)
                self.assert_legal_path(maze, result)
                self.assertEqual(result.statistics.path_length, rows + cols - 2)
                self.assertEqual(result.statistics.path_cost, rows + cols - 2)

    def test_weighted_start_and_goal_use_destination_cost_rules(self) -> None:
        maze = Maze(1, 3)
        maze.set_cost(maze.start, 9)
        maze.set_cost((0, 1), 4)
        maze.set_cost(maze.goal, 7)

        result = AStarSearch().search(maze)

        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)
        self.assertEqual(result.statistics.path_cost, 11)
        self.assertEqual(
            result.statistics.path_cost,
            calculate_path_cost(maze, result.path),
        )

    def test_identical_endpoints_succeed_without_expansion_or_start_cost(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                maze.set_cost(maze.start, 9)
                result = AStarSearch().search(maze)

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

    def test_unreachable_goal_has_empty_path_and_exploration_counts(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_wall((1, 0))

        result = AStarSearch().search(maze)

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

    def test_events_and_statistics_match_actual_exploration(self) -> None:
        weighted = Maze(2, 3)
        weighted.set_endpoints((0, 0), (0, 2))
        weighted.set_cost((0, 1), 9)
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))

        for maze in (Maze(1, 1), weighted, unreachable):
            with self.subTest(dimensions=(maze.rows, maze.cols), goal=maze.goal):
                result = AStarSearch().search(maze)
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

                self.assertEqual(
                    result.events[0],
                    SearchEvent(SearchEventType.DISCOVERED, maze.start),
                )
                self.assertEqual(len(discovered), len(set(discovered)))
                self.assertEqual(len(expanded), len(set(expanded)))
                self.assertEqual(len(discovered), result.statistics.nodes_discovered)
                self.assertEqual(len(expanded), result.statistics.nodes_expanded)
                if result.found:
                    self.assertIn(maze.goal, discovered)
                    self.assertNotIn(maze.goal, expanded)
                    self.assertLess(
                        result.events.index(
                            SearchEvent(SearchEventType.DISCOVERED, maze.goal)
                        ),
                        len(result.events) - 1,
                    )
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
                    self.assertNotIn(
                        SearchEventType.GOAL_FOUND,
                        tuple(event.event_type for event in result.events),
                    )

    def test_invalid_input_propagates_endpoint_validation_errors(self) -> None:
        algorithm = AStarSearch()
        for invalid in (None, "maze", 123):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    algorithm.search(invalid)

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

            with self.subTest(malformed=endpoint):
                maze = Maze(3, 3)
                setattr(maze, f"_{endpoint}", [0, 0])
                with self.assertRaises(TypeError):
                    algorithm.search(maze)

    def test_repeated_searches_and_instances_preserve_maze_state(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 5)
        grid = maze.grid
        rows = tuple(maze.grid)
        before = (maze.snapshot(), maze.start, maze.goal)
        algorithm = AStarSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)
        third = AStarSearch().search(maze)
        other = Maze(1, 3)
        other_result = algorithm.search(other)

        self.assertEqual(first, second)
        self.assertEqual(first, third)
        self.assertEqual(other_result, AStarSearch().search(other))
        self.assertNotEqual(first.path, other_result.path)
        self.assertEqual(vars(algorithm), {})
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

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
            result, elapsed = measure_search_execution(AStarSearch(), restored)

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

        result = AStarSearch().search(maze)

        self.assertTrue(result.found)
        self.assertEqual(len(result.path), 1500)
        self.assertEqual(result.path, tuple((0, column) for column in range(1500)))
        self.assertEqual(result.statistics, SearchStatistics(1500, 1499, 1499, 1499))


if __name__ == "__main__":
    unittest.main()
