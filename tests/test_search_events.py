import unittest
from dataclasses import FrozenInstanceError, fields
from enum import StrEnum

from maze.search.events import SearchEvent, SearchEventType


class TestSearchEventType(unittest.TestCase):
    def test_event_types_have_exact_names_and_unique_values(self) -> None:
        expected = (
            ("DISCOVERED", "discovered"),
            ("EXPANDED", "expanded"),
            ("GOAL_FOUND", "goal_found"),
        )

        self.assertTrue(issubclass(SearchEventType, StrEnum))
        self.assertEqual(
            tuple(
                (name, member.value)
                for name, member in SearchEventType.__members__.items()
            ),
            expected,
        )
        self.assertEqual(
            len({member.value for member in SearchEventType.__members__.values()}),
            3,
        )


class TestSearchEvent(unittest.TestCase):
    def test_each_event_type_can_be_created_and_preserved(self) -> None:
        for event_type in SearchEventType:
            with self.subTest(event_type=event_type):
                event = SearchEvent(event_type, (2, 3))

                self.assertIs(event.event_type, event_type)
                self.assertEqual(event.position, (2, 3))
                self.assertEqual(
                    tuple(field.name for field in fields(event)),
                    ("event_type", "position"),
                )

    def test_valid_coordinate_tuples_are_preserved(self) -> None:
        for position in ((0, 0), (1, 2), (5, 7)):
            with self.subTest(position=position):
                event = SearchEvent(SearchEventType.DISCOVERED, position)

                self.assertEqual(event.position, position)
                self.assertIsInstance(event.position, tuple)

    def test_event_type_must_be_an_enum_member(self) -> None:
        for event_type in ("discovered", "expanded", "goal_found", 123, True, None):
            with self.subTest(event_type=event_type):
                with self.assertRaises(TypeError):
                    SearchEvent(event_type, (1, 2))

    def test_position_must_be_a_pair_of_integers(self) -> None:
        for position in (
            None,
            [1, 2],
            (1,),
            (1, 2, 3),
            (1.5, 2),
            ("1", 2),
            (True, 2),
            (1, False),
        ):
            with self.subTest(position=position):
                with self.assertRaises(TypeError):
                    SearchEvent(SearchEventType.EXPANDED, position)

    def test_event_fields_cannot_be_reassigned(self) -> None:
        event = SearchEvent(SearchEventType.DISCOVERED, (1, 2))

        for name, value in (
            ("event_type", SearchEventType.EXPANDED),
            ("position", (2, 2)),
        ):
            with self.subTest(name=name):
                with self.assertRaises(FrozenInstanceError):
                    setattr(event, name, value)

    def test_coordinate_components_cannot_be_modified_in_place(self) -> None:
        event = SearchEvent(SearchEventType.DISCOVERED, (1, 2))

        with self.assertRaises(TypeError):
            event.position[0] = 3

        self.assertEqual(event.position, (1, 2))

    def test_events_compare_by_type_and_position(self) -> None:
        event = SearchEvent(SearchEventType.DISCOVERED, (1, 2))

        self.assertEqual(event, SearchEvent(SearchEventType.DISCOVERED, (1, 2)))
        self.assertNotEqual(event, SearchEvent(SearchEventType.EXPANDED, (1, 2)))
        self.assertNotEqual(event, SearchEvent(SearchEventType.DISCOVERED, (2, 1)))

    def test_creating_another_event_does_not_change_the_first(self) -> None:
        first = SearchEvent(SearchEventType.DISCOVERED, (1, 2))
        second = SearchEvent(SearchEventType.GOAL_FOUND, (3, 4))

        self.assertIsNot(first, second)
        self.assertEqual(first.event_type, SearchEventType.DISCOVERED)
        self.assertEqual(first.position, (1, 2))
        self.assertEqual(second.position, (3, 4))

    def test_position_is_not_checked_against_a_maze(self) -> None:
        event = SearchEvent(SearchEventType.GOAL_FOUND, (-1, 99))

        self.assertEqual(event.position, (-1, 99))
