import unittest
from dataclasses import FrozenInstanceError, fields

from maze.search.result import SearchResult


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
        self.assertEqual(tuple(field.name for field in fields(result)), ("found", "path"))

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
