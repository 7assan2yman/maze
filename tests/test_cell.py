import unittest
from dataclasses import FrozenInstanceError, fields

from maze.cell import Cell


class TestCell(unittest.TestCase):
    def test_default_cell_is_walkable(self) -> None:
        self.assertFalse(Cell().is_wall)

    def test_default_movement_cost_is_one(self) -> None:
        self.assertEqual(Cell().cost, 1)

    def test_wall_cell_can_be_created(self) -> None:
        wall = Cell(is_wall=True)

        self.assertTrue(wall.is_wall)
        self.assertEqual(wall.cost, 1)

    def test_weighted_walkable_cell_can_be_created(self) -> None:
        weighted = Cell(cost=5)

        self.assertFalse(weighted.is_wall)
        self.assertEqual(weighted.cost, 5)

    def test_fields_expose_expected_values(self) -> None:
        cell = Cell(is_wall=True, cost=7)

        self.assertEqual((cell.is_wall, cell.cost), (True, 7))
        self.assertEqual(tuple(field.name for field in fields(Cell)), ("is_wall", "cost"))

    def test_zero_cost_is_rejected_for_all_cells(self) -> None:
        for is_wall in (False, True):
            with self.subTest(is_wall=is_wall):
                with self.assertRaises(ValueError):
                    Cell(is_wall=is_wall, cost=0)

    def test_negative_cost_is_rejected_for_all_cells(self) -> None:
        for is_wall in (False, True):
            with self.subTest(is_wall=is_wall):
                with self.assertRaises(ValueError):
                    Cell(is_wall=is_wall, cost=-1)

    def test_float_cost_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            Cell(cost=1.5)

    def test_string_cost_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            Cell(cost="5")

    def test_boolean_cost_is_rejected(self) -> None:
        for cost in (False, True):
            with self.subTest(cost=cost):
                with self.assertRaises(TypeError):
                    Cell(cost=cost)

    def test_non_boolean_wall_status_is_rejected(self) -> None:
        for is_wall in (0, 1, "yes", None):
            with self.subTest(is_wall=is_wall):
                with self.assertRaises(TypeError):
                    Cell(is_wall=is_wall)

    def test_properties_cannot_be_reassigned(self) -> None:
        cell = Cell(cost=3)

        with self.assertRaises(FrozenInstanceError):
            cell.cost = 5
        with self.assertRaises(FrozenInstanceError):
            cell.is_wall = True

        self.assertEqual((cell.is_wall, cell.cost), (False, 3))

    def test_cells_with_identical_properties_are_equal(self) -> None:
        self.assertEqual(Cell(is_wall=True, cost=3), Cell(is_wall=True, cost=3))

    def test_cells_with_different_properties_are_unequal(self) -> None:
        self.assertNotEqual(Cell(), Cell(is_wall=True))
        self.assertNotEqual(Cell(), Cell(cost=2))
