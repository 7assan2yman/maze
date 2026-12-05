import heapq
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.bfs import BreadthFirstSearch
from maze.search.cost import calculate_path_cost
from maze.search.dfs import DepthFirstSearch
from maze.search.events import SearchEvent, SearchEventType
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.ucs import UniformCostSearch


class TestUniformCostSearch(unittest.TestCase):
    def assert_legal_path(self, maze: Maze, result: SearchResult) -> None:
        self.assertTrue(result.found)
        self.assertEqual(result.path[0], maze.start)
        self.assertEqual(result.path[-1], maze.goal)
        for source, destination in zip(result.path, result.path[1:]):
            self.assertIn(destination, maze.get_neighbors(source))

    def test_default_two_by_two_has_deterministic_path_and_events(self) -> None:
        result = UniformCostSearch().search(Maze(2, 2))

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

    def test_uniform_rectangular_row_and_column_mazes(self) -> None:
        cases = (
            (3, 4, ((0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3))),
            (1, 5, tuple((0, column) for column in range(5))),
            (5, 1, tuple((row, 0) for row in range(5))),
        )
        algorithm: SearchAlgorithm = UniformCostSearch()

        for rows, cols, expected_path in cases:
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                result = algorithm.search(maze)

                self.assertIsInstance(result, SearchResult)
                self.assert_legal_path(maze, result)
                self.assertEqual(result.path, expected_path)
                self.assertEqual(result.statistics.path_length, rows + cols - 2)
                self.assertEqual(result.statistics.path_cost, rows + cols - 2)

        self.assertNotIn(SearchAlgorithm, UniformCostSearch.__mro__)

    def test_walls_require_a_legal_detour(self) -> None:
        maze = Maze(3, 4)
        maze.set_endpoints((0, 0), (0, 3))
        maze.set_wall((0, 1))

        result = UniformCostSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2), (0, 3)),
        )
        self.assertEqual(result.statistics.path_length, 5)
        self.assertEqual(result.statistics.path_cost, 5)

    def test_relocated_endpoints_use_current_start_and_goal(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((2, 2), (0, 0))

        result = UniformCostSearch().search(maze)

        self.assert_legal_path(maze, result)
        self.assertEqual(
            result.path,
            ((2, 2), (1, 2), (0, 2), (0, 1), (0, 0)),
        )
        self.assertEqual(result.statistics.path_cost, 4)

    def test_equal_cost_entries_follow_neighbor_insertion_order(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (1, 0))
        for corner in ((0, 0), (0, 2), (2, 0), (2, 2)):
            maze.set_wall(corner)

        result = UniformCostSearch().search(maze)

        self.assertEqual(result.path, ((1, 1), (1, 0)))
        self.assertEqual(result.statistics, SearchStatistics(5, 4, 1, 1))
        self.assertEqual(
            result.events,
            (
                SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                SearchEvent(SearchEventType.EXPANDED, (1, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 2)),
                SearchEvent(SearchEventType.DISCOVERED, (2, 1)),
                SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                SearchEvent(SearchEventType.EXPANDED, (0, 1)),
                SearchEvent(SearchEventType.EXPANDED, (1, 2)),
                SearchEvent(SearchEventType.EXPANDED, (2, 1)),
                SearchEvent(SearchEventType.GOAL_FOUND, (1, 0)),
            ),
        )

    def test_weighted_maze_takes_longer_cheaper_path_with_exact_trace(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)

        result = UniformCostSearch().search(maze)

        self.assertEqual(
            result,
            SearchResult(
                found=True,
                path=((0, 0), (1, 0), (1, 1), (1, 2), (0, 2)),
                statistics=SearchStatistics(6, 4, 4, 4),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (0, 0)),
                    SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
                    SearchEvent(SearchEventType.EXPANDED, (1, 0)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 1)),
                    SearchEvent(SearchEventType.EXPANDED, (1, 1)),
                    SearchEvent(SearchEventType.DISCOVERED, (1, 2)),
                    SearchEvent(SearchEventType.EXPANDED, (1, 2)),
                    SearchEvent(SearchEventType.DISCOVERED, (0, 2)),
                    SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),
                ),
            ),
        )
        self.assertNotIn(
            SearchEvent(SearchEventType.EXPANDED, (0, 1)), result.events
        )
        self.assertEqual(calculate_path_cost(maze, result.path), 4)

    def test_bfs_and_dfs_can_choose_shorter_but_more_expensive_path(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        results = (
            UniformCostSearch().search(maze),
            BreadthFirstSearch().search(maze),
            DepthFirstSearch().search(maze),
        )

        for result in results:
            with self.subTest(path=result.path):
                self.assertIsInstance(result, SearchResult)
                self.assertIsInstance(result.statistics, SearchStatistics)
                self.assert_legal_path(maze, result)
                self.assertEqual(
                    result.statistics.path_cost,
                    calculate_path_cost(maze, result.path),
                )

        ucs, bfs, dfs = results
        self.assertEqual(
            (ucs.statistics.path_length, ucs.statistics.path_cost), (4, 4)
        )
        self.assertEqual(
            (bfs.statistics.path_length, bfs.statistics.path_cost), (2, 10)
        )
        self.assertEqual(
            (dfs.statistics.path_length, dfs.statistics.path_cost), (2, 10)
        )

    def test_start_goal_and_large_destination_costs(self) -> None:
        weighted = Maze(1, 3)
        weighted.set_cost(weighted.start, 9)
        weighted.set_cost((0, 1), 4)
        weighted.set_cost(weighted.goal, 7)
        large = Maze(1, 2)
        large.set_cost(large.goal, 10**30)

        for maze, expected_cost in ((weighted, 11), (large, 10**30)):
            with self.subTest(cost=expected_cost):
                result = UniformCostSearch().search(maze)
                self.assert_legal_path(maze, result)
                self.assertEqual(result.statistics.path_cost, expected_cost)
                self.assertEqual(
                    result.statistics.path_cost,
                    calculate_path_cost(maze, result.path),
                )

    def test_equal_cost_alternative_preserves_first_parent_and_heap_entry(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost((0, 1), 2)
        maze.set_cost((1, 0), 2)
        pushed: list[tuple[int, int, Coordinate]] = []
        original_push = heapq.heappush

        def record_push(
            frontier: list[tuple[int, int, Coordinate]],
            entry: tuple[int, int, Coordinate],
        ) -> None:
            pushed.append(entry)
            original_push(frontier, entry)

        with patch("maze.search.ucs.heapq.heappush", side_effect=record_push):
            result = UniformCostSearch().search(maze)

        self.assertEqual(result.path, ((0, 0), (0, 1), (1, 1)))
        self.assertEqual(result.statistics.path_cost, 3)
        self.assertEqual(
            [entry for entry in pushed if entry[2] == maze.goal],
            [(3, 3, maze.goal)],
        )
        self.assertEqual(
            result.events.count(SearchEvent(SearchEventType.DISCOVERED, maze.goal)),
            1,
        )

    def test_improved_route_skips_stale_entry_without_duplicate_events(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_wall((1, 2))
        maze.set_cost((0, 1), 9)
        maze.set_cost(maze.goal, 20)
        original_movement_cost = maze.get_movement_cost
        original_pop = heapq.heappop
        popped: list[tuple[int, Coordinate]] = []

        def edge_cost(source: Coordinate, destination: Coordinate) -> int:
            if (source, destination) == ((1, 1), (0, 1)):
                return 1
            return original_movement_cost(source, destination)

        def record_pop(
            frontier: list[tuple[int, int, Coordinate]],
        ) -> tuple[int, int, Coordinate]:
            entry = original_pop(frontier)
            popped.append((entry[0], entry[2]))
            return entry

        with patch.object(maze, "get_movement_cost", side_effect=edge_cost):
            with patch("maze.search.ucs.heapq.heappop", side_effect=record_pop):
                result = UniformCostSearch().search(maze)
            self.assertEqual(
                result.statistics.path_cost,
                calculate_path_cost(maze, result.path),
            )

        self.assertEqual(
            result.path,
            ((0, 0), (1, 0), (1, 1), (0, 1), (0, 2)),
        )
        self.assertEqual(result.statistics, SearchStatistics(5, 4, 4, 23))
        self.assertEqual(popped.count((9, (0, 1))), 1)
        self.assertLess(popped.index((3, (0, 1))), popped.index((9, (0, 1))))
        self.assertLess(popped.index((9, (0, 1))), popped.index((23, (0, 2))))
        self.assertEqual(
            result.events.count(SearchEvent(SearchEventType.DISCOVERED, (0, 1))),
            1,
        )
        self.assertEqual(
            result.events.count(SearchEvent(SearchEventType.EXPANDED, (0, 1))),
            1,
        )

    def test_unreachable_goals_keep_exploration_counts(self) -> None:
        isolated = Maze(3, 3)
        isolated.set_wall((0, 1))
        isolated.set_wall((1, 0))
        partial = Maze(2, 3)
        partial.set_wall((0, 2))
        partial.set_wall((1, 1))

        for maze, discovered in ((isolated, 1), (partial, 3)):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                result = UniformCostSearch().search(maze)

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
            UniformCostSearch().search(isolated).events,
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
                result = UniformCostSearch().search(maze)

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

    def test_events_and_statistics_match_actual_exploration(self) -> None:
        weighted = Maze(2, 3)
        weighted.set_endpoints((0, 0), (0, 2))
        weighted.set_cost((0, 1), 9)
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))

        for maze in (Maze(1, 1), weighted, unreachable):
            with self.subTest(dimensions=(maze.rows, maze.cols), goal=maze.goal):
                result = UniformCostSearch().search(maze)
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
        algorithm = UniformCostSearch()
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

            with self.subTest(malformed=endpoint):
                maze = Maze(3, 3)
                setattr(maze, f"_{endpoint}", [0, 0])
                with self.assertRaises(TypeError):
                    algorithm.search(maze)

    def test_repeated_searches_instances_and_mazes_are_independent(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 5)
        grid = maze.grid
        rows = tuple(maze.grid)
        before = (maze.snapshot(), maze.start, maze.goal)
        algorithm = UniformCostSearch()

        first = algorithm.search(maze)
        second = algorithm.search(maze)
        third = UniformCostSearch().search(maze)
        other = Maze(1, 3)
        other_result = algorithm.search(other)

        self.assertEqual(first, second)
        self.assertEqual(first, third)
        self.assertEqual(other_result, UniformCostSearch().search(other))
        self.assertNotEqual(first.path, other_result.path)
        self.assertEqual(vars(algorithm), {})
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_search_after_reset_uses_current_maze_cells(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        algorithm = UniformCostSearch()

        before = algorithm.search(maze)
        maze.reset()
        after = algorithm.search(maze)

        self.assertEqual(before.statistics.path_cost, 4)
        self.assertEqual(before.statistics.path_length, 4)
        self.assertEqual(after.path, ((0, 0), (0, 1), (0, 2)))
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
                UniformCostSearch(), restored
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

        result = UniformCostSearch().search(maze)

        self.assertTrue(result.found)
        self.assertEqual(len(result.path), 1500)
        self.assertEqual(result.path, tuple((0, column) for column in range(1500)))
        self.assertEqual(result.statistics, SearchStatistics(1500, 1499, 1499, 1499))


if __name__ == "__main__":
    unittest.main()
