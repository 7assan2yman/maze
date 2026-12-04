import unittest
from unittest.mock import patch

from maze.maze import Maze
from maze.search.result import SearchResult
from maze.search.timing import measure_search_execution


class RecordingSearch:
    def __init__(self, result: SearchResult, events: list[str] | None = None) -> None:
        self.result = result
        self.events = events
        self.calls = 0
        self.received_maze: Maze | None = None

    def search(self, maze: Maze) -> SearchResult:
        self.calls += 1
        self.received_maze = maze
        if self.events is not None:
            self.events.append("search")
        return self.result


class OtherSearch:
    def search(self, maze: Maze) -> SearchResult:
        return SearchResult(found=False)


class RaisingSearch:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls = 0

    def search(self, maze: Maze) -> SearchResult:
        self.calls += 1
        raise self.error


class TestMeasureSearchExecution(unittest.TestCase):
    def test_success_preserves_result_and_passes_exact_maze_once(self) -> None:
        maze = Maze(1, 1)
        expected = SearchResult(found=True, path=((0, 0),))
        algorithm = RecordingSearch(expected)

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[100.0, 100.125],
        ) as timer:
            result, elapsed = measure_search_execution(algorithm, maze)

        self.assertIs(result, expected)
        self.assertTrue(result.found)
        self.assertEqual(result.path, (maze.start,))
        self.assertIs(algorithm.received_maze, maze)
        self.assertEqual(algorithm.calls, 1)
        self.assertIsInstance(elapsed, float)
        self.assertEqual(elapsed, 0.125)
        self.assertEqual(timer.call_count, 2)

    def test_unsuccessful_result_is_preserved_and_timed(self) -> None:
        expected = SearchResult(found=False)
        algorithm = RecordingSearch(expected)

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[10.0, 10.5],
        ):
            result, elapsed = measure_search_execution(algorithm, Maze(2, 2))

        self.assertIs(result, expected)
        self.assertFalse(result.found)
        self.assertEqual(result.path, ())
        self.assertEqual(elapsed, 0.5)
        self.assertEqual(algorithm.calls, 1)

    def test_timer_reads_surround_only_the_search_call(self) -> None:
        events: list[str] = []
        readings = iter((50.0, 50.25))
        algorithm = RecordingSearch(SearchResult(found=False), events)

        def read_clock() -> float:
            events.append("clock")
            return next(readings)

        with patch("maze.search.timing.time.perf_counter", side_effect=read_clock):
            _, elapsed = measure_search_execution(algorithm, Maze(1, 1))

        self.assertEqual(events, ["clock", "search", "clock"])
        self.assertEqual(elapsed, 0.25)

    def test_duration_is_unrounded_seconds_and_can_be_zero(self) -> None:
        algorithm = RecordingSearch(SearchResult(found=False))

        for start, end in (
            (100.0, 100.0),
            (100.0, 100.000123456),
            (100.0, 102.5),
        ):
            with self.subTest(start=start, end=end):
                with patch(
                    "maze.search.timing.time.perf_counter",
                    side_effect=[start, end],
                ):
                    _, elapsed = measure_search_execution(algorithm, Maze(1, 1))
                self.assertIsInstance(elapsed, float)
                self.assertEqual(elapsed, end - start)

    def test_repeated_measurements_each_execute_once(self) -> None:
        expected = SearchResult(found=False)
        algorithm = RecordingSearch(expected)
        maze = Maze(1, 1)

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[0.0, 1.0, 10.0, 11.0],
        ) as timer:
            first = measure_search_execution(algorithm, maze)
            second = measure_search_execution(algorithm, maze)

        self.assertIs(first[0], expected)
        self.assertIs(second[0], expected)
        self.assertEqual((first[1], second[1]), (1.0, 1.0))
        self.assertEqual(algorithm.calls, 2)
        self.assertEqual(timer.call_count, 4)

    def test_different_search_classes_use_the_same_interface(self) -> None:
        maze = Maze(1, 1)
        algorithms = (
            RecordingSearch(SearchResult(found=True, path=((0, 0),))),
            OtherSearch(),
        )

        for algorithm in algorithms:
            with self.subTest(algorithm=type(algorithm).__name__):
                with patch(
                    "maze.search.timing.time.perf_counter",
                    side_effect=[3.0, 3.25],
                ):
                    result, elapsed = measure_search_execution(algorithm, maze)
                self.assertIsInstance(result, SearchResult)
                self.assertEqual(elapsed, 0.25)

    def test_timing_does_not_modify_maze(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 5)
        grid = maze.grid
        snapshot = maze.snapshot()
        endpoints = (maze.start, maze.goal)

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[1.0, 1.5],
        ):
            measure_search_execution(RecordingSearch(SearchResult(found=False)), maze)

        self.assertIs(maze.grid, grid)
        self.assertEqual(maze.snapshot(), snapshot)
        self.assertEqual((maze.start, maze.goal), endpoints)

    def test_original_algorithm_exception_propagates_without_retry(self) -> None:
        error = ValueError("invalid search")
        algorithm = RaisingSearch(error)

        with patch(
            "maze.search.timing.time.perf_counter",
            side_effect=[1.0],
        ) as timer:
            with self.assertRaises(ValueError) as raised:
                measure_search_execution(algorithm, Maze(3, 3))

        self.assertIs(raised.exception, error)
        self.assertEqual(algorithm.calls, 1)
        self.assertEqual(timer.call_count, 1)
