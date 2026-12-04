import unittest
from typing import get_args, get_origin

from maze.coordinates import Coordinate, DIRECTIONS


class TestCoordinate(unittest.TestCase):
    def test_coordinate_is_a_pair_of_integers(self) -> None:
        self.assertIs(get_origin(Coordinate), tuple)
        self.assertEqual(get_args(Coordinate), (int, int))

    def test_coordinate_uses_row_column_order(self) -> None:
        coordinate: Coordinate = (2, 3)
        row, column = coordinate

        self.assertEqual(row, 2)
        self.assertEqual(column, 3)


class TestDirections(unittest.TestCase):
    def test_directions_contain_four_offsets(self) -> None:
        self.assertEqual(len(DIRECTIONS), 4)

    def test_directions_are_ordered_up_right_down_left(self) -> None:
        self.assertEqual(DIRECTIONS, ((-1, 0), (0, 1), (1, 0), (0, -1)))

    def test_each_direction_changes_one_axis_by_one_unit(self) -> None:
        for row_offset, column_offset in DIRECTIONS:
            with self.subTest(offset=(row_offset, column_offset)):
                self.assertEqual(abs(row_offset) + abs(column_offset), 1)

    def test_directions_have_no_duplicates(self) -> None:
        self.assertEqual(len(set(DIRECTIONS)), len(DIRECTIONS))
