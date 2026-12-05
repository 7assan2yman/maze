import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost
from maze.search.dfs import DepthFirstSearch
from maze.search.events import SearchEvent, SearchEventType
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution


class TestDepthFirstSearch(unittest.TestCase):
    def assert_legal_path(self, maze: Maze, result: SearchResult) -> None:
        self.assertTrue(result.found)
        self.assertEqual(result.path[0], maze.start)
        self.assertEqual(result.path[-1], maze.goal)
        self.assertEqual(len(result.path), len(set(result.path)))
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))

    def test_two_by_two_has_exact_depth_first_trace(self) -> None:
        result = DepthFirstSearch().search(Maze(2, 2))

        self.assertEqual(
            result,
            SearchResult(
                found=True,
                path=((0, 0), (0, 1), (1, 1)),
                statistics=SearchStatistics(3, 2, 2, 2),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 0)),
                    SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                    SearchEvent(SearchEventType.GOAL_FOUND, (1, 1)),
                ),
            ),
        )
        self.assertNotIn(
            (1, 0),
            tuple(event.position for event in result.events),
        )

    def test_open_rectangular_row_and_column_mazes(self) -> None:
        cases = (
            (3, 4, ((0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3))),
            (1, 5, tuple((0, column) for column in range(5))),
            (5, 1, tuple((row, 0) for row in range(5))),
        )
        algorithm: SearchAlgorithm = DepthFirstSearch()

        for rows, cols, expected_path in cases:
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                result = algorithm.search(maze)

                self.assertIsInstance(result, SearchResult)
                self.assert_legal_path(maze, result)
                self.assertEqual(result.path, expected_path)
                self.assertEqual(result.statistics.path_length, len(expected_path) - 1)
                self.assertEqual(result.statistics.path_cost, len(expected_path) - 1)

        self.assertNotIn(SearchAlgorithm, DepthFirstSearch.__mro__)

    def test_relocated_endpoints_follow_up_then_right(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (0, 2))

        result = DepthFirstSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(result.path, ((1, 1), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)

    def test_center_explores_up_right_down_left_in_order(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (1, 0))
        for corner in ((0, 0), (0, 2), (2, 0), (2, 2)):
            maze.set_wall(corner)

        result = DepthFirstSearch().search(maze)

        self.assertEqual(result.path, ((1, 1), (1, 0)))
        self.assertEqual(result.statistics, SearchStatistics(5, 4, 1, 1))
        self.assertEqual(
            result.events,
            (
                SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                SearchEvent(SearchEventType.EXPANDED, (1, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 2)),
                SearchEvent(SearchEventType.EXPANDED, (1, 2)),
                SearchEvent(SearchEventType.DISCOVERED, (2, 1)),
                SearchEvent(SearchEventType.EXPANDED, (2, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                SearchEvent(SearchEventType.GOAL_FOUND, (1, 0)),
            ),
        )

    def test_dead_end_backtracks_to_start_and_excludes_dead_branch(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 2))
        maze.set_wall((1, 1))

        result = DepthFirstSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2)),
        )
        self.assertNotIn((0, 1), result.path)
        self.assertEqual(result.statistics, SearchStatistics(6, 5, 4, 4))
        self.assertEqual(
            result.events[:6],
            (
                SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                SearchEvent(SearchEventType.EXPANDED, (0, 0)),
                SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                SearchEvent(SearchEventType.EXPANDED, (1, 0)),
            ),
        )

    def test_backtracking_resumes_a_nonroot_frames_next_neighbor(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 2))

        result = DepthFirstSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2)),
        )
        self.assertNotIn((0, 2), result.path)
        self.assertEqual(result.statistics, SearchStatistics(6, 5, 4, 4))
        self.assertEqual(
            result.events[4:8],
            (
                SearchEvent(SearchEventType.DISCOVERED, (0, 2)),
                SearchEvent(SearchEventType.EXPANDED, (0, 2)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                SearchEvent(SearchEventType.EXPANDED, (1, 1)),
            ),
        )
        self.assertEqual(
            result.events.count(SearchEvent(SearchEventType.EXPANDED, (0, 1))),
            1,
        )

    def test_depth_first_can_be_longer_than_breadth_first(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (1, 0))

        depth_first = DepthFirstSearch().search(maze)
        breadth_first = BreadthFirstSearch().search(maze)

        for result in (depth_first, breadth_first):
            with self.subTest(algorithm=result is depth_first):
                self.assertIsInstance(result, SearchResult)
                self.assertIsInstance(result.statistics, SearchStatistics)
                self.assert_legal_path(maze, result)

        self.assertEqual(
            depth_first.path,
            ((0, 0), (0, 1), (0, 2), (1, 2), (1, 1), (1, 0)),
        )
        self.assertEqual(breadth_first.path, ((0, 0), (1, 0)))
        self.assertEqual(depth_first.statistics.path_length, 5)
        self.assertEqual(breadth_first.statistics.path_length, 1)
        self.assertGreater(
            depth_first.statistics.path_length,
            breadth_first.statistics.path_length,
        )

    def test_weighted_cells_change_cost_but_not_traversal_order(self) -> None:
        unweighted = Maze(2, 3)
        unweighted.set_endpoints((0, 0), (1, 0))
        weighted = Maze.from_json(unweighted.to_json())
        weighted.set_cost(weighted.start, 7)
        weighted.set_cost((0, 1), 8)
        weighted.set_cost(weighted.goal, 5)

        baseline = DepthFirstSearch().search(unweighted)
        result = DepthFirstSearch().search(weighted)

        self.assertEqual(result.path, baseline.path)
        self.assertEqual(result.events, baseline.events)
        self.assertEqual(result.statistics.path_length, 5)
        self.assertEqual(result.statistics.path_cost, 16)
        self.assertEqual(
            result.statistics.path_cost,
            calculate_path_cost(weighted, result.path),
        )
        self.assertEqual(
            calculate_path_cost(weighted, ((0, 0), (1, 0))), 5
        )
        self.assertGreater(result.statistics.path_cost, 5)

    def test_unreachable_goals_keep_exploration_counts(self) -> None:
        isolated = Maze(3, 3)
        isolated.set_wall((0, 1))
        isolated.set_wall((1, 0))
        partial = Maze(2, 3)
        partial.set_wall((0, 2))
        partial.set_wall((1, 1))

        for maze, discovered in ((isolated, 1), (partial, 3)):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                result = DepthFirstSearch().search(maze)

                self.assertFalse(result.found)
                self.assertEqual(result.path, ())
                self.assertIsInstance(result.statistics, SearchStatistics)
                self.assertEqual(result.statistics.nodes_discovered, discovered)
                self.assertEqual(result.statistics.nodes_expanded, discovered)
                self.assertIsNone(result.statistics.path_length)
                self.assertIsNone(result.statistics.path_cost)
                self.assertNotIn(
                    SearchEventType.GOAL_FOUND,
                    tuple(event.event_type for event in result.events),
                )

        self.assertEqual(
            DepthFirstSearch().search(isolated).events,
            (
                SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            ),
        )

    def test_identical_start_and_goal_never_expand_or_charge_start(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                maze.set_cost(maze.start, 9)
                result = DepthFirstSearch().search(maze)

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

    def test_event_counts_and_path_metrics_match_actual_traversal(self) -> None:
        backtracking = Maze(3, 3)
        backtracking.set_wall((1, 2))
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))

        for maze in (Maze(1, 1), backtracking, unreachable):
            with self.subTest(dimensions=(maze.rows, maze.cols), goal=maze.goal):
                result = DepthFirstSearch().search(maze)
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

    def test_invalid_input_propagates_endpoint_validation_errors(self) -> None:
        algorithm = DepthFirstSearch()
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
        maze.set_wall((1, 2))
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 5)
        grid = maze.grid
        rows = tuple(maze.grid)
        before = (maze.snapshot(), maze.start, maze.goal)
        algorithm = DepthFirstSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)
        third = DepthFirstSearch().search(maze)
        other = Maze(1, 3)
        other_result = algorithm.search(other)

        self.assertEqual(first, second)
        self.assertEqual(first, third)
        self.assertEqual(other_result, DepthFirstSearch().search(other))
        self.assertNotEqual(first.path, other_result.path)
        self.assertEqual(vars(algorithm), {})
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_search_after_reset_uses_current_maze_cells(self) -> None:
        maze = Maze(2, 3)
        maze.set_wall((0, 1))
        maze.set_cost(maze.goal, 7)
        algorithm = DepthFirstSearch()

        before = algorithm.search(maze)
        maze.reset()
        after = algorithm.search(maze)

        self.assertEqual(before.path, ((0, 0), (1, 0), (1, 1), (1, 2)))
        self.assertEqual(before.statistics.path_cost, 9)
        self.assertEqual(after.path, ((0, 0), (0, 1), (0, 2), (1, 2)))
        self.assertEqual(after.statistics.path_cost, 3)
        self.assertEqual((maze.start, maze.goal), ((0, 0), (1, 2)))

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
                DepthFirstSearch(), restored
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

    def test_long_corridor_is_solved_without_recursion(self) -> None:
        maze = Maze(1, 1500)

        result = DepthFirstSearch().search(maze)

        self.assertTrue(result.found)
        self.assertEqual(len(result.path), 1500)
        self.assertEqual(result.path, tuple((0, column) for column in range(1500)))
        self.assertEqual(result.statistics, SearchStatistics(1500, 1499, 1499, 1499))


if __name__ == "__main__":
    unittest.main()
