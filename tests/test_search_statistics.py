import unittest
from dataclasses import FrozenInstanceError, fields

from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics


class TestSearchStatistics(unittest.TestCase):
    def test_defaults_have_no_search_activity_or_solution_metrics(self) -> None:
        stats = SearchStatistics()

        self.assertEqual(stats.nodes_discovered, 0)
        self.assertEqual(stats.nodes_expanded, 0)
        self.assertIsNone(stats.path_length)
        self.assertIsNone(stats.path_cost)
        self.assertEqual(
            tuple(field.name for field in fields(stats)),
            ("nodes_discovered", "nodes_expanded", "path_length", "path_cost"),
        )

    def test_successful_statistics_store_all_four_values(self) -> None:
        stats = SearchStatistics(
            nodes_discovered=20,
            nodes_expanded=15,
            path_length=8,
            path_cost=12,
        )

        self.assertEqual(
            (
                stats.nodes_discovered,
                stats.nodes_expanded,
                stats.path_length,
                stats.path_cost,
            ),
            (20, 15, 8, 12),
        )

    def test_unsuccessful_search_can_have_nonzero_exploration_counts(self) -> None:
        stats = SearchStatistics(nodes_discovered=15, nodes_expanded=15)

        self.assertEqual((stats.nodes_discovered, stats.nodes_expanded), (15, 15))
        self.assertIsNone(stats.path_length)
        self.assertIsNone(stats.path_cost)

    def test_trivial_solution_accepts_zero_path_length_and_cost(self) -> None:
        for expanded in (0, 1):
            with self.subTest(nodes_expanded=expanded):
                stats = SearchStatistics(
                    nodes_discovered=1,
                    nodes_expanded=expanded,
                    path_length=0,
                    path_cost=0,
                )
                self.assertEqual((stats.path_length, stats.path_cost), (0, 0))

    def test_weighted_path_cost_can_exceed_length(self) -> None:
        stats = SearchStatistics(path_length=2, path_cost=10)

        self.assertEqual((stats.path_length, stats.path_cost), (2, 10))

    def test_expansions_can_exceed_unique_discoveries(self) -> None:
        stats = SearchStatistics(nodes_discovered=1, nodes_expanded=3)

        self.assertEqual((stats.nodes_discovered, stats.nodes_expanded), (1, 3))

    def test_large_positive_integers_are_accepted(self) -> None:
        large = 10**30
        stats = SearchStatistics(
            nodes_discovered=large,
            nodes_expanded=large + 1,
            path_length=large,
            path_cost=large + 2,
        )

        self.assertEqual(stats.path_cost, large + 2)
        self.assertEqual(stats.nodes_expanded, large + 1)

    def test_exploration_counts_reject_invalid_values(self) -> None:
        invalid_values = (
            (-1, ValueError),
            (1.5, TypeError),
            ("1", TypeError),
            (True, TypeError),
            (False, TypeError),
            (None, TypeError),
        )

        for name in ("nodes_discovered", "nodes_expanded"):
            for value, error in invalid_values:
                with self.subTest(name=name, value=value):
                    with self.assertRaises(error):
                        SearchStatistics(**{name: value})

    def test_path_metrics_reject_invalid_values(self) -> None:
        invalid_values = (
            (-1, ValueError),
            (0.5, TypeError),
            ("1", TypeError),
            (True, TypeError),
            (False, TypeError),
        )

        for name in ("path_length", "path_cost"):
            for value, error in invalid_values:
                with self.subTest(name=name, value=value):
                    metrics = {"path_length": 0, "path_cost": 0}
                    metrics[name] = value
                    with self.assertRaises(error):
                        SearchStatistics(**metrics)

    def test_path_metrics_must_be_present_together(self) -> None:
        for metrics in (
            {"path_length": 5, "path_cost": None},
            {"path_length": None, "path_cost": 12},
        ):
            with self.subTest(metrics=metrics):
                with self.assertRaises(ValueError):
                    SearchStatistics(**metrics)

    def test_fields_cannot_be_reassigned(self) -> None:
        stats = SearchStatistics(10, 7, 4, 9)

        for name, value in (
            ("nodes_discovered", 20),
            ("nodes_expanded", 20),
            ("path_length", 5),
            ("path_cost", 15),
        ):
            with self.subTest(name=name):
                with self.assertRaises(FrozenInstanceError):
                    setattr(stats, name, value)

    def test_statistics_compare_by_value_and_are_independent(self) -> None:
        first = SearchStatistics(nodes_discovered=3, nodes_expanded=2)
        identical = SearchStatistics(nodes_discovered=3, nodes_expanded=2)
        different = SearchStatistics(nodes_discovered=4, nodes_expanded=2)

        self.assertIsNot(first, identical)
        self.assertEqual(first, identical)
        self.assertNotEqual(first, different)
        self.assertEqual((first.nodes_discovered, first.nodes_expanded), (3, 2))

    def test_stats_can_store_length_and_cost_from_solution_models(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost((0, 1), 5)
        result = SearchResult(found=True, path=((0, 0), (0, 1), (1, 1)))

        stats = SearchStatistics(
            nodes_discovered=3,
            nodes_expanded=2,
            path_length=len(result.path) - 1,
            path_cost=calculate_path_cost(maze, result.path),
        )

        self.assertEqual((stats.path_length, stats.path_cost), (2, 6))

    def test_failed_result_can_have_absent_path_metrics(self) -> None:
        result = SearchResult(found=False)
        stats = SearchStatistics(nodes_discovered=5, nodes_expanded=6)

        self.assertFalse(result.found)
        self.assertEqual(result.path, ())
        self.assertEqual((stats.path_length, stats.path_cost), (None, None))
