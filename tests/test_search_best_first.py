import heapq
import unittest
from collections.abc import Callable
from unittest.mock import patch

from maze.cell import Cell
from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.best_first import _best_first_search, _manhattan_distance
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics


def relaxation_fixture() -> tuple[Maze, Callable[[Coordinate, Coordinate], int]]:
    """Allow one cheaper incoming edge to exercise route improvement."""
    maze = Maze(2, 3)
    maze.set_endpoints((0, 0), (0, 2))
    maze.set_wall((1, 2))
    maze.set_cost((0, 1), 9)
    maze.set_cost(maze.goal, 20)
    original_cost = maze.get_movement_cost

    def edge_cost(source: Coordinate, destination: Coordinate) -> int:
        if (source, destination) == ((1, 1), (0, 1)):
            return 1
        return original_cost(source, destination)

    return maze, edge_cost


class TestBestFirstSearch(unittest.TestCase):
    def test_manhattan_distance_uses_rows_and_columns(self) -> None:
        cases = (
            ((1, 2), (1, 2), 0),
            ((0, 0), (0, 4), 4),
            ((0, 0), (3, 0), 3),
            ((0, 0), (3, 4), 7),
            ((3, 4), (1, 2), 4),
        )
        for start, goal, expected in cases:
            with self.subTest(start=start, goal=goal):
                self.assertEqual(_manhattan_distance(start, goal), expected)
                self.assertEqual(_manhattan_distance(goal, start), expected)

        maze = Maze(4, 5)
        before = _manhattan_distance(maze.start, maze.goal)
        maze.set_wall((1, 1))
        maze.set_cost((2, 2), 50)
        self.assertEqual(_manhattan_distance(maze.start, maze.goal), before)

    def test_priority_callback_receives_accumulated_cost_and_distance(self) -> None:
        maze = Maze(1, 3)
        maze.set_cost((0, 1), 8)
        maze.set_cost(maze.goal, 4)
        calls: list[tuple[int, int]] = []

        def priority(g: int, h: int) -> int:
            calls.append((g, h))
            return h

        result = _best_first_search(maze, priority=priority, relax=False)

        self.assertEqual(calls, [(0, 2), (8, 1), (12, 0)])
        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics.path_cost, 12)

    def test_priority_policy_changes_weighted_search_order(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)

        heuristic_only = _best_first_search(
            maze, priority=lambda g, h: h, relax=False
        )
        cost_plus_heuristic = _best_first_search(
            maze, priority=lambda g, h: g + h, relax=True
        )

        self.assertEqual(heuristic_only.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(heuristic_only.statistics.path_cost, 10)
        self.assertEqual(
            cost_plus_heuristic.path,
            ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2)),
        )
        self.assertEqual(cost_plus_heuristic.statistics.path_cost, 4)
        for result in (heuristic_only, cost_plus_heuristic):
            with self.subTest(path=result.path):
                self.assertIsInstance(result, SearchResult)
                self.assertEqual(
                    result.statistics.path_cost,
                    calculate_path_cost(maze, result.path),
                )

    def test_equal_priority_uses_insertion_order_over_coordinates(self) -> None:
        maze = Maze(3, 3)
        maze.set_endpoints((1, 1), (1, 0))
        for corner in ((0, 0), (0, 2), (2, 0), (2, 2)):
            maze.set_wall(corner)

        result = _best_first_search(maze, priority=lambda g, h: 0, relax=False)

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

    def test_relax_disabled_keeps_first_discovered_route(self) -> None:
        maze, edge_cost = relaxation_fixture()
        pushed: list[tuple[int, int, int, Coordinate]] = []
        original_push = heapq.heappush

        def record_push(
            frontier: list[tuple[int, int, int, Coordinate]],
            entry: tuple[int, int, int, Coordinate],
        ) -> None:
            pushed.append(entry)
            original_push(frontier, entry)

        with patch.object(maze, "get_movement_cost", side_effect=edge_cost):
            with patch(
                "maze.search.best_first.heapq.heappush", side_effect=record_push
            ):
                result = _best_first_search(
                    maze, priority=lambda g, h: g + h, relax=False
                )
            self.assertEqual(calculate_path_cost(maze, result.path), 29)

        self.assertEqual(result.path, ((0, 0), (0, 1), (0, 2)))
        self.assertEqual(result.statistics, SearchStatistics(5, 4, 2, 29))
        self.assertEqual([entry[3] for entry in pushed].count((0, 1)), 1)
        self.assertEqual(
            result.events.count(SearchEvent(SearchEventType.DISCOVERED, (0, 1))),
            1,
        )

    def test_relax_enabled_replaces_parent_and_skips_stale_entry(self) -> None:
        maze, edge_cost = relaxation_fixture()
        popped: list[tuple[int, Coordinate]] = []
        original_pop = heapq.heappop

        def record_pop(
            frontier: list[tuple[int, int, int, Coordinate]],
        ) -> tuple[int, int, int, Coordinate]:
            entry = original_pop(frontier)
            popped.append((entry[2], entry[3]))
            return entry

        with patch.object(maze, "get_movement_cost", side_effect=edge_cost):
            with patch(
                "maze.search.best_first.heapq.heappop", side_effect=record_pop
            ):
                result = _best_first_search(
                    maze, priority=lambda g, h: g + h, relax=True
                )
            self.assertEqual(calculate_path_cost(maze, result.path), 23)

        self.assertEqual(
            result.path, ((0, 0), (1, 0), (1, 1), (0, 1), (0, 2))
        )
        self.assertEqual(result.statistics, SearchStatistics(5, 4, 4, 23))
        self.assertLess(popped.index((3, (0, 1))), popped.index((9, (0, 1))))
        self.assertLess(popped.index((9, (0, 1))), popped.index((23, (0, 2))))
        for event_type in (SearchEventType.DISCOVERED, SearchEventType.EXPANDED):
            with self.subTest(event_type=event_type):
                self.assertEqual(
                    result.events.count(SearchEvent(event_type, (0, 1))), 1
                )

    def test_relax_enabled_rejects_equal_and_worse_routes(self) -> None:
        original_push = heapq.heappush
        for lower_cost in (1, 2):
            with self.subTest(lower_cost=lower_cost):
                maze = Maze(2, 2)
                maze.set_cost((1, 0), lower_cost)
                maze.set_cost(maze.goal, 10)
                pushed: list[tuple[int, int, int, Coordinate]] = []

                def record_push(
                    frontier: list[tuple[int, int, int, Coordinate]],
                    entry: tuple[int, int, int, Coordinate],
                ) -> None:
                    pushed.append(entry)
                    original_push(frontier, entry)

                with patch(
                    "maze.search.best_first.heapq.heappush",
                    side_effect=record_push,
                ):
                    result = _best_first_search(
                        maze, priority=lambda g, h: g + h, relax=True
                    )

                self.assertEqual(result.path, ((0, 0), (0, 1), (1, 1)))
                self.assertEqual(result.statistics.path_cost, 11)
                self.assertEqual([entry[3] for entry in pushed].count(maze.goal), 1)

    def test_trivial_and_unreachable_results_have_expected_metrics(self) -> None:
        trivial = Maze(1, 1)
        trivial.set_cost(trivial.start, 9)
        found = _best_first_search(trivial, priority=lambda g, h: h, relax=False)
        self.assertEqual(
            found,
            SearchResult(
                found=True,
                path=(trivial.start,),
                statistics=SearchStatistics(1, 0, 0, 0),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, trivial.start),
                    SearchEvent(SearchEventType.GOAL_FOUND, trivial.goal),
                ),
            ),
        )

        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))
        failed = _best_first_search(
            unreachable, priority=lambda g, h: h, relax=False
        )
        self.assertEqual(
            failed,
            SearchResult(
                found=False,
                statistics=SearchStatistics(1, 1, None, None),
                events=(
                    SearchEvent(SearchEventType.DISCOVERED, unreachable.start),
                    SearchEvent(SearchEventType.EXPANDED, unreachable.start),
                ),
            ),
        )

    def test_events_and_statistics_match_real_exploration(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        for priority, relax in (
            (lambda g, h: h, False),
            (lambda g, h: g + h, True),
        ):
            with self.subTest(relax=relax):
                result = _best_first_search(maze, priority=priority, relax=relax)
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
                self.assertIn(maze.goal, discovered)
                self.assertNotIn(maze.goal, expanded)
                self.assertEqual(
                    result.events[-1],
                    SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
                )
                self.assertEqual(result.statistics.path_length, len(result.path) - 1)
                self.assertEqual(
                    result.statistics.path_cost,
                    calculate_path_cost(maze, result.path),
                )

    def test_validation_and_repeated_calls_preserve_maze(self) -> None:
        for invalid in (None, "maze", 123):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    _best_first_search(
                        invalid, priority=lambda g, h: h, relax=False
                    )

        for endpoint in ("start", "goal"):
            with self.subTest(endpoint=endpoint):
                blocked = Maze(3, 3)
                row, column = getattr(blocked, endpoint)
                blocked.grid[row][column] = Cell(is_wall=True)
                with self.assertRaises(ValueError):
                    _best_first_search(
                        blocked, priority=lambda g, h: h, relax=False
                    )

        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        snapshot = maze.snapshot()
        grid = maze.grid
        rows = tuple(maze.grid)
        endpoints = (maze.start, maze.goal)
        def priority(g: int, h: int) -> int:
            return h

        first = _best_first_search(maze, priority=priority, relax=False)
        second = _best_first_search(maze, priority=priority, relax=False)

        self.assertEqual(first, second)
        self.assertIs(maze.grid, grid)
        for current_row, original_row in zip(maze.grid, rows):
            self.assertIs(current_row, original_row)
        self.assertEqual(maze.snapshot(), snapshot)
        self.assertEqual((maze.start, maze.goal), endpoints)

    def test_reconstructed_path_cost_mismatch_is_internal_error(self) -> None:
        with patch("maze.search.best_first.calculate_path_cost", return_value=99):
            with self.assertRaisesRegex(RuntimeError, "path cost differs"):
                _best_first_search(
                    Maze(1, 1), priority=lambda g, h: h, relax=False
                )


if __name__ == "__main__":
    unittest.main()
