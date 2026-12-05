import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution


class TestBreadthFirstSearch(unittest.TestCase):
    def test_open_mazes_and_corridors_have_shortest_legal_paths(self) -> None:
        cases = (
            (2, 2, ((0, 0), (0, 1), (1, 1))),
            (
                3,
                5,
                ((0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (1, 4), (2, 4)),
            ),
            (1, 5, tuple((0, column) for column in range(5))),
            (5, 1, tuple((row, 0) for row in range(5))),
        )
        algorithm: SearchAlgorithm = BreadthFirstSearch()

        for rows, cols, expected_path in cases:
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                result = algorithm.search(maze)

                self.assertIsInstance(result, SearchResult)
                self.assertTrue(result.found)
                self.assertEqual(result.path, expected_path)
                self.assertEqual(result.path[0], maze.start)
                self.assertEqual(result.path[-1], maze.goal)
                self.assertEqual(result.statistics.path_length, rows + cols - 2)
                self.assertEqual(result.statistics.path_cost, rows + cols - 2)
                for source, destination in zip(result.path, result.path[1:]):
                    self.assertIn(destination, maze.get_neighbors(source))

        self.assertNotIn(SearchAlgorithm, BreadthFirstSearch.__mro__)

    def test_default_two_by_two_has_exact_path_events_and_statistics(self) -> None:
        result = BreadthFirstSearch().search(Maze(2, 2))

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

    def test_walls_require_detour_with_minimum_moves(self) -> None:
        maze = Maze(3, 4)
        maze.set_endpoints((0, 0), (0, 3))
        maze.set_wall((0, 1))

        result = BreadthFirstSearch().search(maze)

        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2), (0, 3)),
        )
        self.assertEqual(result.statistics.path_length, 5)
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))

    def test_multiple_routes_keep_first_shortest_parent(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))

        result = BreadthFirstSearch().search(maze)

        self.assertEqual(
            result.path,
            ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2)),
        )
        self.assertEqual(result.statistics.path_length, 4)
        self.assertEqual(result.statistics.path_cost, 4)

    def test_relocated_endpoints_follow_neighbor_order(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((2, 2), (0, 0))

        result = BreadthFirstSearch().search(maze)

        self.assertEqual(
            result.path,
            ((2, 2), (1, 2), (0, 2), (0, 1), (0, 0)),
        )
        self.assertEqual(result.statistics.path_length, 4)

    def test_weighted_short_path_is_chosen_over_cheaper_detour(self) -> None:
        unweighted = Maze(2, 4)
        unweighted.set_endpoints((0, 0), (0, 3))
        weighted = Maze.from_json(unweighted.to_json())
        weighted.set_cost((0, 1), 9)

        baseline = BreadthFirstSearch().search(unweighted)
        result = BreadthFirstSearch().search(weighted)

        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2), (0, 3)))
        self.assertEqual(result.statistics.path_length, 3)
        self.assertEqual(result.statistics.path_cost, 11)
        self.assertEqual(
            result.statistics.path_cost,
            calculate_path_cost(weighted, result.path),
        )
        self.assertEqual(baseline.path, result.path)
        self.assertEqual(baseline.events, result.events)
        self.assertLess(
            result.events.index(SearchEvent(SearchEventType.EXPANDED, (0, 1))),
            result.events.index(SearchEvent(SearchEventType.EXPANDED, (1, 0))),
        )
        self.assertEqual(
            calculate_path_cost(
                weighted,
                ((0, 0), (1, 0), (1, 1), (1, 2), (1, 3), (0, 3)),
            ),
            5,
        )

    def test_start_cost_is_ignored_and_goal_cost_is_charged(self) -> None:
        maze = Maze(1, 3)
        maze.set_cost(maze.start, 9)
        maze.set_cost((0, 1), 4)
        maze.set_cost(maze.goal, 7)

        result = BreadthFirstSearch().search(maze)

        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_length, 2)
        self.assertEqual(result.statistics.path_cost, 11)

    def test_unreachable_goals_keep_exploration_counts(self) -> None:
        isolated = Maze(3, 3)
        isolated.set_wall((0, 1))
        isolated.set_wall((1, 0))
        partial = Maze(2, 3)
        partial.set_wall((0, 2))
        partial.set_wall((1, 1))

        for maze, discovered in ((isolated, 1), (partial, 3)):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                result = BreadthFirstSearch().search(maze)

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
            BreadthFirstSearch().search(isolated).events,
            (
                SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            ),
        )

    def test_identical_start_and_goal_never_expand(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                maze.set_cost(maze.start, 9)
                result = BreadthFirstSearch().search(maze)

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

    def test_event_counts_and_goal_semantics_match_statistics(self) -> None:
        reachable = Maze(3, 3)
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))

        for maze in (reachable, unreachable):
            with self.subTest(reachable=maze is reachable):
                result = BreadthFirstSearch().search(maze)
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

    def test_invalid_input_raises_existing_validation_errors(self) -> None:
        algorithm = BreadthFirstSearch()
        for value in (None, "maze", 123):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    algorithm.search(value)

        for endpoint in ("start", "goal"):
            with self.subTest(endpoint=endpoint):
                maze = Maze(3, 3)
                row, column = getattr(maze, endpoint)
                maze.grid[row][column] = Cell(is_wall=True)
                with self.assertRaisesRegex(
                    ValueError, f"^{endpoint} position cannot be a wall$"
                ):
                    algorithm.search(maze)

        for endpoint in ("start", "goal"):
            with self.subTest(out_of_bounds=endpoint):
                maze = Maze(3, 3)
                setattr(maze, f"_{endpoint}", (3, 0))
                with self.assertRaises(IndexError):
                    algorithm.search(maze)

    def test_repeated_searches_and_instances_preserve_maze_state(self) -> None:
        maze = Maze(3, 4)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 5)
        grid = maze.grid
        rows = tuple(maze.grid)
        before = (maze.snapshot(), maze.start, maze.goal)
        algorithm = BreadthFirstSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)
        third = BreadthFirstSearch().search(maze)

        self.assertEqual(first, second)
        self.assertEqual(first, third)
        self.assertEqual(vars(algorithm), {})
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_search_after_reset_reads_current_cells(self) -> None:
        maze = Maze(2, 3)
        maze.set_wall((0, 1))
        maze.set_cost(maze.goal, 7)
        algorithm = BreadthFirstSearch()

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
                BreadthFirstSearch(), restored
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
        maze = Maze(1, 1501)

        result = BreadthFirstSearch().search(maze)

        self.assertTrue(result.found)
        self.assertEqual(len(result.path), 1501)
        self.assertEqual(result.path, tuple((0, column) for column in range(1501)))
        self.assertEqual(result.statistics, SearchStatistics(1501, 1500, 1500, 1500))


if __name__ == "__main__":
    unittest.main()
