import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from maze.cell import Cell
from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.interface import SearchAlgorithm
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution
from maze.search.validation import validate_search_endpoints


def weighted_fixture() -> tuple[
    Maze,
    dict[Coordinate, Coordinate | None],
    tuple[Coordinate, ...],
]:
    maze = Maze(3, 3)
    maze.set_wall((1, 1))
    maze.set_cost((0, 1), 5)
    maze.set_cost((0, 2), 2)
    parents = {
        (0, 0): None,
        (0, 1): (0, 0),
        (0, 2): (0, 1),
        (1, 2): (0, 2),
        (2, 2): (1, 2),
    }
    expected_path = ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2))
    return maze, parents, expected_path


class DummySearch:
    def __init__(self, result: SearchResult) -> None:
        self.result = result
        self.calls = 0
        self.received_maze: Maze | None = None

    def search(self, maze: Maze) -> SearchResult:
        self.calls += 1
        self.received_maze = maze
        return self.result


class RaisingSearch:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls = 0

    def search(self, maze: Maze) -> SearchResult:
        self.calls += 1
        raise self.error


class TestSearchInfrastructureIntegration(unittest.TestCase):
    def test_successful_weighted_search_workflow(self) -> None:
        maze, parents, expected_path = weighted_fixture()
        before = maze.snapshot()

        self.assertIsNone(validate_search_endpoints(maze))
        path = reconstruct_path(parents, maze.start, maze.goal)
        cost = calculate_path_cost(maze, path)
        statistics = SearchStatistics(
            nodes_discovered=5,
            nodes_expanded=4,
            path_length=len(path) - 1,
            path_cost=cost,
        )
        events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.EXPANDED, maze.start),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
        )
        result = SearchResult(
            found=True,
            path=path,
            statistics=statistics,
            events=events,
        )

        self.assertTrue(result.found)
        self.assertEqual(result.path, expected_path)
        self.assertIs(result.statistics, statistics)
        self.assertEqual(result.statistics.path_length, len(result.path) - 1)
        self.assertEqual(result.statistics.path_cost, calculate_path_cost(maze, result.path))
        self.assertIs(result.events, events)
        self.assertEqual(
            (
                statistics.nodes_discovered,
                statistics.nodes_expanded,
                statistics.path_length,
                statistics.path_cost,
            ),
            (5, 4, 4, 9),
        )
        self.assertEqual(maze.snapshot(), before)

    def test_unsuccessful_search_workflow(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((0, 1))
        maze.set_wall((1, 0))
        parents = {maze.start: None}

        self.assertIsNone(validate_search_endpoints(maze))
        path = reconstruct_path(parents, maze.start, maze.goal)
        statistics = SearchStatistics(
            nodes_discovered=1,
            nodes_expanded=1,
            path_length=None,
            path_cost=None,
        )
        events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.EXPANDED, maze.start),
        )
        result = SearchResult(
            found=False,
            path=path,
            statistics=statistics,
            events=events,
        )

        self.assertFalse(result.found)
        self.assertEqual(result.path, ())
        self.assertIs(result.statistics, statistics)
        self.assertIs(result.events, events)
        self.assertEqual((statistics.nodes_discovered, statistics.nodes_expanded), (1, 1))
        self.assertIsNone(statistics.path_length)
        self.assertIsNone(statistics.path_cost)

    def test_start_equals_goal_workflow(self) -> None:
        relocated = Maze(3, 3)
        relocated.set_endpoints((1, 1), (1, 1))
        relocated.set_cost((1, 1), 9)

        for maze in (Maze(1, 1), relocated):
            with self.subTest(dimensions=(maze.rows, maze.cols)):
                self.assertIsNone(validate_search_endpoints(maze))
                path = reconstruct_path({maze.start: None}, maze.start, maze.goal)
                cost = calculate_path_cost(maze, path)
                statistics = SearchStatistics(1, 0, len(path) - 1, cost)
                result = SearchResult(found=True, path=path, statistics=statistics)

                self.assertEqual(path, (maze.start,))
                self.assertTrue(result.found)
                self.assertIs(result.statistics, statistics)
                self.assertEqual(
                    (result.statistics.path_length, result.statistics.path_cost),
                    (0, 0),
                )
                self.assertEqual(cost, 0)
                self.assertNotEqual(statistics.path_length, SearchStatistics().path_length)

    def test_search_interface_and_timing_work_together(self) -> None:
        maze, _, expected_path = weighted_fixture()
        snapshot = maze.snapshot()
        success_events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
        )
        failure_events = (SearchEvent(SearchEventType.DISCOVERED, maze.start),)

        for expected in (
            SearchResult(
                found=True,
                path=expected_path,
                statistics=SearchStatistics(5, 4, 4, 9),
                events=success_events,
            ),
            SearchResult(
                found=False,
                statistics=SearchStatistics(1, 1),
                events=failure_events,
            ),
        ):
            with self.subTest(found=expected.found):
                dummy = DummySearch(expected)
                algorithm: SearchAlgorithm = dummy
                with patch(
                    "maze.search.timing.time.perf_counter",
                    side_effect=[10.0, 10.25],
                ):
                    result, elapsed = measure_search_execution(algorithm, maze)

                self.assertIs(result, expected)
                self.assertIs(result.statistics, expected.statistics)
                self.assertIs(result.events, expected.events)
                self.assertEqual(dummy.calls, 1)
                self.assertIs(dummy.received_maze, maze)
                self.assertEqual(elapsed, 0.25)
                self.assertEqual(maze.snapshot(), snapshot)

    def test_visualization_events_use_search_coordinates(self) -> None:
        maze, _, expected_path = weighted_fixture()
        before = maze.snapshot()
        events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.EXPANDED, maze.start),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.EXPANDED, (0, 1)),
            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
        )
        result = SearchResult(found=True, path=expected_path, events=events)

        self.assertIs(result.events, events)
        self.assertEqual(
            tuple(event.event_type for event in events),
            (
                SearchEventType.DISCOVERED,
                SearchEventType.EXPANDED,
                SearchEventType.DISCOVERED,
                SearchEventType.EXPANDED,
                SearchEventType.GOAL_FOUND,
            ),
        )
        self.assertEqual(events[0].position, result.path[0])
        self.assertEqual(events[2].position, result.path[1])
        self.assertEqual(events[-1].position, result.path[-1])
        for event in events:
            with self.subTest(event=event):
                self.assertTrue(all(type(index) is int for index in event.position))
                self.assertFalse(maze.get_cell(event.position).is_wall)
        with self.assertRaises(FrozenInstanceError):
            events[0].position = (1, 0)
        self.assertEqual(maze.snapshot(), before)
        self.assertEqual(result.path, expected_path)

    def test_json_round_trip_preserves_search_inputs(self) -> None:
        maze, parents, expected_path = weighted_fixture()

        restored = Maze.from_json(maze.to_json())

        self.assertEqual((restored.rows, restored.cols), (maze.rows, maze.cols))
        self.assertEqual((restored.start, restored.goal), (maze.start, maze.goal))
        self.assertEqual(restored.snapshot(), maze.snapshot())
        self.assertTrue(restored.get_cell((1, 1)).is_wall)
        self.assertEqual(restored.get_cell((0, 1)).cost, 5)
        self.assertEqual(restored.get_cell((0, 2)).cost, 2)
        self.assertIsNone(validate_search_endpoints(restored))
        self.assertEqual(
            reconstruct_path(parents, restored.start, restored.goal),
            expected_path,
        )
        self.assertEqual(calculate_path_cost(maze, expected_path), 9)
        self.assertEqual(calculate_path_cost(restored, expected_path), 9)

    def test_relocated_endpoints_integrate_with_restored_maze(self) -> None:
        maze, _, _ = weighted_fixture()
        maze.set_endpoints((0, 1), (2, 1))
        parents = {
            (0, 1): None,
            (0, 2): (0, 1),
            (1, 2): (0, 2),
            (2, 2): (1, 2),
            (2, 1): (2, 2),
        }
        expected_path = ((0, 1), (0, 2), (1, 2), (2, 2), (2, 1))
        restored = Maze.from_json(maze.to_json())

        for candidate in (maze, restored):
            with self.subTest(restored=candidate is restored):
                self.assertEqual((candidate.start, candidate.goal), ((0, 1), (2, 1)))
                self.assertIsNone(validate_search_endpoints(candidate))
                path = reconstruct_path(parents, candidate.start, candidate.goal)
                result = SearchResult(found=True, path=path)
                self.assertEqual(result.path, expected_path)
                self.assertEqual(calculate_path_cost(candidate, path), 5)

    def test_search_helpers_preserve_maze_parent_and_model_state(self) -> None:
        maze, parents, expected_path = weighted_fixture()
        statistics = SearchStatistics(5, 4, 4, 9)
        event = SearchEvent(SearchEventType.GOAL_FOUND, maze.goal)
        result = SearchResult(True, expected_path, statistics, (event,))
        grid = maze.grid
        snapshot = maze.snapshot()
        endpoints = (maze.start, maze.goal)
        original_parents = parents.copy()
        original_result = (result.found, result.path, result.statistics, result.events)
        original_statistics = (
            statistics.nodes_discovered,
            statistics.nodes_expanded,
            statistics.path_length,
            statistics.path_cost,
        )
        original_event = (event.event_type, event.position)

        validate_search_endpoints(maze)
        path = reconstruct_path(parents, maze.start, maze.goal)
        self.assertEqual(calculate_path_cost(maze, path), 9)

        self.assertIs(maze.grid, grid)
        self.assertEqual(maze.snapshot(), snapshot)
        self.assertEqual((maze.start, maze.goal), endpoints)
        self.assertEqual(parents, original_parents)
        self.assertEqual(
            (result.found, result.path, result.statistics, result.events),
            original_result,
        )
        self.assertEqual(
            (
                statistics.nodes_discovered,
                statistics.nodes_expanded,
                statistics.path_length,
                statistics.path_cost,
            ),
            original_statistics,
        )
        self.assertEqual((event.event_type, event.position), original_event)

    def test_invalid_search_data_is_rejected(self) -> None:
        maze, _, _ = weighted_fixture()
        maze.grid[0][0] = Cell(is_wall=True)
        with self.assertRaisesRegex(ValueError, "start position cannot be a wall"):
            validate_search_endpoints(maze)

        maze, _, _ = weighted_fixture()
        broken_parents = {maze.start: None, maze.goal: (1, 0)}
        with self.assertRaises(ValueError):
            reconstruct_path(broken_parents, maze.start, maze.goal)
        for invalid_path in (
            ((0, 0), (0, 2)),
            ((0, 0), (0, 1), (1, 1)),
        ):
            with self.subTest(path=invalid_path):
                with self.assertRaises(ValueError):
                    calculate_path_cost(maze, invalid_path)
        with self.assertRaises(ValueError):
            SearchStatistics(path_length=4, path_cost=None)

    def test_algorithm_exceptions_propagate_through_timing(self) -> None:
        maze, _, _ = weighted_fixture()
        error = RuntimeError("search failed")
        dummy = RaisingSearch(error)
        algorithm: SearchAlgorithm = dummy

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[10.0],
        ) as timer:
            with self.assertRaises(RuntimeError) as raised:
                measure_search_execution(algorithm, maze)

        self.assertIs(raised.exception, error)
        self.assertEqual(dummy.calls, 1)
        self.assertEqual(timer.call_count, 1)
