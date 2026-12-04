import unittest
from dataclasses import FrozenInstanceError, fields

from maze.search.events import SearchEvent, SearchEventType
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics


class TestSearchResult(unittest.TestCase):
    def test_successful_result_preserves_complete_ordered_path(self) -> None:
        path = ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2))

        result = SearchResult(found=True, path=path)

        self.assertIs(result.found, True)
        self.assertEqual(result.path, path)
        self.assertIsInstance(result.path, tuple)
        self.assertEqual(result.path[0], (0, 0))
        self.assertEqual(result.path[-1], (2, 2))
        self.assertEqual(len(result.path), 5)
        self.assertEqual(
            tuple(field.name for field in fields(result)),
            ("found", "path", "statistics", "events"),
        )

    def test_repeated_coordinates_are_preserved(self) -> None:
        path = ((0, 0), (0, 1), (0, 0))

        self.assertEqual(SearchResult(found=True, path=path).path, path)

    def test_single_coordinate_path_is_successful(self) -> None:
        result = SearchResult(found=True, path=((0, 0),))

        self.assertIs(result.found, True)
        self.assertEqual(result.path, ((0, 0),))

    def test_unsuccessful_result_defaults_to_empty_path(self) -> None:
        result = SearchResult(found=False)

        self.assertIs(result.found, False)
        self.assertEqual(result.path, ())

    def test_unsuccessful_result_accepts_explicit_empty_path(self) -> None:
        self.assertEqual(SearchResult(found=False, path=()).path, ())

    def test_found_must_be_boolean(self) -> None:
        for value in (1, 0, "yes", None):
            with self.subTest(found=value):
                with self.assertRaises(TypeError):
                    SearchResult(found=value)

    def test_path_must_be_a_tuple(self) -> None:
        for path in ([(0, 0)], None, "invalid"):
            with self.subTest(path=path):
                with self.assertRaises(TypeError):
                    SearchResult(found=True, path=path)

    def test_path_coordinates_must_be_pairs_of_integers(self) -> None:
        for coordinate in (
            (1,),
            (1, 2, 3),
            [1, 2],
            (1.5, 2),
            ("1", 2),
            (True, 2),
            (1, False),
        ):
            with self.subTest(coordinate=coordinate):
                with self.assertRaises(TypeError):
                    SearchResult(found=True, path=((0, 0), coordinate))

    def test_found_result_requires_a_path(self) -> None:
        with self.assertRaises(ValueError):
            SearchResult(found=True, path=())

    def test_unsuccessful_result_requires_an_empty_path(self) -> None:
        with self.assertRaises(ValueError):
            SearchResult(found=False, path=((0, 0),))

    def test_fields_cannot_be_reassigned(self) -> None:
        result = SearchResult(found=True, path=((0, 0), (0, 1)))

        for name, value in (("found", False), ("path", ())):
            with self.subTest(name=name):
                with self.assertRaises(FrozenInstanceError):
                    setattr(result, name, value)

    def test_path_and_coordinates_cannot_be_modified_in_place(self) -> None:
        result = SearchResult(found=True, path=((0, 0), (0, 1)))

        with self.assertRaises(TypeError):
            result.path[0] = (1, 0)
        with self.assertRaises(TypeError):
            result.path[0][0] = 1

        self.assertEqual(result.path, ((0, 0), (0, 1)))

    def test_results_compare_by_their_data(self) -> None:
        first = SearchResult(found=True, path=((0, 0), (0, 1)))

        self.assertEqual(first, SearchResult(found=True, path=((0, 0), (0, 1))))
        self.assertNotEqual(first, SearchResult(found=True, path=((0, 0),)))
        self.assertNotEqual(first, SearchResult(found=False))

    def test_results_are_independent(self) -> None:
        first = SearchResult(found=False)
        second = SearchResult(found=True, path=((0, 0),))

        self.assertIsNot(first, second)
        self.assertEqual(first.path, ())
        self.assertEqual(second.path, ((0, 0),))

    def test_coordinates_are_not_checked_against_a_maze(self) -> None:
        path = ((-1, 99), (8, 4))

        self.assertEqual(SearchResult(found=True, path=path).path, path)

    def test_new_fields_default_without_breaking_existing_constructors(self) -> None:
        for result in (
            SearchResult(found=False),
            SearchResult(found=True, path=((0, 0),)),
            SearchResult(True, ((0, 0),)),
        ):
            with self.subTest(result=result):
                self.assertIsNone(result.statistics)
                self.assertEqual(result.events, ())

    def test_successful_result_carries_matching_statistics(self) -> None:
        statistics = SearchStatistics(3, 2, 2, 7)

        result = SearchResult(
            found=True,
            path=((0, 0), (0, 1), (1, 1)),
            statistics=statistics,
        )

        self.assertIs(result.statistics, statistics)
        self.assertEqual(result.statistics.path_length, len(result.path) - 1)
        self.assertEqual(result.statistics.path_cost, 7)

    def test_unsuccessful_result_carries_exploration_data(self) -> None:
        statistics = SearchStatistics(nodes_discovered=3, nodes_expanded=2)
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
        )

        result = SearchResult(found=False, statistics=statistics, events=events)

        self.assertEqual(result.path, ())
        self.assertIs(result.statistics, statistics)
        self.assertIsNone(result.statistics.path_length)
        self.assertIsNone(result.statistics.path_cost)
        self.assertIs(result.events, events)

    def test_invalid_statistics_types_are_rejected(self) -> None:
        for statistics in ({"nodes_discovered": 1}, "statistics", 1, []):
            with self.subTest(statistics=statistics):
                with self.assertRaises(TypeError):
                    SearchResult(found=False, statistics=statistics)

    def test_invalid_event_containers_and_entries_are_rejected(self) -> None:
        event = SearchEvent(SearchEventType.DISCOVERED, (0, 0))
        for events in ([], None, "events", ("discovered",), (event, None)):
            with self.subTest(events=events):
                with self.assertRaises(TypeError):
                    SearchResult(found=False, events=events)

    def test_statistics_must_match_result_path_metrics(self) -> None:
        cases = (
            (True, ((0, 0), (0, 1)), SearchStatistics(path_length=4, path_cost=4)),
            (True, ((0, 0), (0, 1)), SearchStatistics()),
            (False, (), SearchStatistics(path_length=0, path_cost=0)),
        )
        for found, path, statistics in cases:
            with self.subTest(found=found, path=path, statistics=statistics):
                with self.assertRaises(ValueError):
                    SearchResult(found=found, path=path, statistics=statistics)

    def test_trivial_success_accepts_zero_length_and_cost(self) -> None:
        statistics = SearchStatistics(1, 0, 0, 0)

        result = SearchResult(True, ((0, 0),), statistics)

        self.assertEqual(result.statistics.path_length, 0)
        self.assertEqual(result.statistics.path_cost, 0)

    def test_events_preserve_order_and_repeated_positions(self) -> None:
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.DISCOVERED, (1, 0)),
            SearchEvent(SearchEventType.GOAL_FOUND, (0, 1)),
        )

        result = SearchResult(True, ((0, 0), (0, 1)), events=events)

        self.assertIs(result.events, events)
        self.assertEqual(result.events, events)
        self.assertEqual(result.events[1].position, result.events[2].position)
        self.assertNotIn(result.events[3].position, result.path)

    def test_statistics_and_events_remain_immutable(self) -> None:
        statistics = SearchStatistics(1, 0, 0, 0)
        event = SearchEvent(SearchEventType.GOAL_FOUND, (0, 0))
        result = SearchResult(True, ((0, 0),), statistics, (event,))

        for name, value in (("statistics", None), ("events", ())):
            with self.subTest(name=name):
                with self.assertRaises(FrozenInstanceError):
                    setattr(result, name, value)
        with self.assertRaises(FrozenInstanceError):
            statistics.path_cost = 1
        with self.assertRaises(FrozenInstanceError):
            event.position = (0, 1)
        with self.assertRaises(TypeError):
            result.events[0] = event

    def test_new_fields_participate_in_equality_without_shared_mutable_state(self) -> None:
        statistics = SearchStatistics(1, 0, 0, 0)
        event = SearchEvent(SearchEventType.DISCOVERED, (0, 0))
        first = SearchResult(True, ((0, 0),), statistics, (event,))
        same = SearchResult(True, ((0, 0),), SearchStatistics(1, 0, 0, 0), (event,))
        different_statistics = SearchResult(
            True, ((0, 0),), SearchStatistics(2, 0, 0, 0), (event,)
        )
        different_events = SearchResult(True, ((0, 0),), statistics, ())
        independent = SearchResult(True, ((0, 0),))

        self.assertEqual(first, same)
        self.assertNotEqual(first, different_statistics)
        self.assertNotEqual(first, different_events)
        self.assertEqual(independent.events, ())
        self.assertIsNone(independent.statistics)
