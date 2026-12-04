import unittest

from maze.search.path import reconstruct_path
from maze.search.result import SearchResult


class TestReconstructPath(unittest.TestCase):
    def test_reconstructs_ordered_path_with_turns_and_unrelated_nodes(self) -> None:
        parents = {
            (0, 0): None,
            (0, 1): (0, 0),
            (1, 1): (0, 1),
            (2, 1): (1, 1),
            (2, 2): (2, 1),
            (9, 9): (8, 8),
        }

        path = reconstruct_path(parents, (0, 0), (2, 2))

        self.assertEqual(path, ((0, 0), (0, 1), (1, 1), (2, 1), (2, 2)))
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (2, 2))

    def test_reconstructs_direct_path(self) -> None:
        parents = {(0, 0): None, (0, 1): (0, 0)}

        self.assertEqual(
            reconstruct_path(parents, (0, 0), (0, 1)),
            ((0, 0), (0, 1)),
        )

    def test_start_equal_to_goal_has_one_coordinate(self) -> None:
        parents = {(0, 0): None}

        self.assertEqual(reconstruct_path(parents, (0, 0), (0, 0)), ((0, 0),))

    def test_reconstruction_does_not_check_maze_bounds_or_adjacency(self) -> None:
        parents = {(0, 0): None, (50, 50): (0, 0)}

        self.assertEqual(
            reconstruct_path(parents, (0, 0), (50, 50)),
            ((0, 0), (50, 50)),
        )

    def test_missing_goal_returns_empty_tuple(self) -> None:
        for parents in (
            {(0, 0): None},
            {(0, 0): None, (0, 1): (0, 0), (1, 1): (0, 1)},
        ):
            with self.subTest(parents=parents):
                path = reconstruct_path(parents, (0, 0), (2, 2))
                self.assertEqual(path, ())
                self.assertIsInstance(path, tuple)

    def test_start_must_exist_and_have_no_parent(self) -> None:
        for parents in (
            {(0, 1): (0, 0)},
            {(0, 0): (1, 0), (0, 1): (0, 0)},
        ):
            with self.subTest(parents=parents):
                with self.assertRaises(ValueError):
                    reconstruct_path(parents, (0, 0), (0, 1))

    def test_missing_intermediate_parent_is_rejected(self) -> None:
        parents = {(0, 0): None, (2, 2): (1, 2)}

        with self.assertRaises(ValueError):
            reconstruct_path(parents, (0, 0), (2, 2))

    def test_chain_ending_at_none_before_start_is_rejected(self) -> None:
        parents = {(0, 0): None, (1, 2): None, (2, 2): (1, 2)}

        with self.assertRaises(ValueError):
            reconstruct_path(parents, (0, 0), (2, 2))

    def test_two_node_and_longer_cycles_are_rejected(self) -> None:
        for parents, goal in (
            ({(0, 0): None, (1, 1): (1, 2), (1, 2): (1, 1)}, (1, 1)),
            (
                {(0, 0): None, (1, 1): (1, 2), (1, 2): (2, 2), (2, 2): (1, 1)},
                (1, 1),
            ),
        ):
            with self.subTest(parents=parents):
                with self.assertRaises(ValueError):
                    reconstruct_path(parents, (0, 0), goal)

    def test_malformed_parent_values_on_chain_are_rejected(self) -> None:
        for parent in (
            [1, 2],
            (1,),
            (1, 2, 3),
            (1.5, 2),
            ("1", 2),
            (True, 2),
            (1, False),
            "invalid",
        ):
            with self.subTest(parent=parent):
                parents = {(0, 0): None, (2, 2): (1, 2), (1, 2): parent}
                with self.assertRaises(TypeError):
                    reconstruct_path(parents, (0, 0), (2, 2))

    def test_non_dictionary_parent_mappings_are_rejected(self) -> None:
        for parents in (None, [], (), "invalid"):
            with self.subTest(parents=parents):
                with self.assertRaises(TypeError):
                    reconstruct_path(parents, (0, 0), (0, 1))

    def test_malformed_start_and_goal_coordinates_are_rejected(self) -> None:
        parents = {(0, 0): None, (0, 1): (0, 0)}
        invalid_coordinates = (
            None,
            [0, 0],
            (1,),
            (1, 2, 3),
            (1.5, 0),
            ("1", 0),
            (True, 0),
            (1, False),
        )

        for coordinate in invalid_coordinates:
            for is_start in (True, False):
                with self.subTest(coordinate=coordinate, is_start=is_start):
                    start = coordinate if is_start else (0, 0)
                    goal = (0, 1) if is_start else coordinate
                    with self.assertRaises(TypeError):
                        reconstruct_path(parents, start, goal)

    def test_reconstruction_is_repeatable_and_does_not_change_parents(self) -> None:
        parents = {(0, 0): None, (0, 1): (0, 0), (1, 1): (0, 1)}
        original = parents.copy()

        first = reconstruct_path(parents, (0, 0), (1, 1))
        second = reconstruct_path(parents, (0, 0), (1, 1))

        self.assertEqual(first, second)
        self.assertEqual(parents, original)
        self.assertIsInstance(first, tuple)
        with self.assertRaises(TypeError):
            first[0] = (9, 9)

    def test_reconstructed_paths_integrate_with_search_result(self) -> None:
        parents = {(0, 0): None, (0, 1): (0, 0)}
        path = reconstruct_path(parents, (0, 0), (0, 1))

        self.assertEqual(SearchResult(found=True, path=path).path, path)

        missing_path = reconstruct_path(parents, (0, 0), (2, 2))
        self.assertEqual(
            SearchResult(found=False, path=missing_path),
            SearchResult(found=False),
        )

    def test_long_parent_chain_is_reconstructed_iteratively(self) -> None:
        parents = {(0, 0): None}
        parents.update({(0, column): (0, column - 1) for column in range(1, 1501)})

        path = reconstruct_path(parents, (0, 0), (0, 1500))

        self.assertEqual(len(path), 1501)
        self.assertEqual((path[0], path[-1]), ((0, 0), (0, 1500)))
