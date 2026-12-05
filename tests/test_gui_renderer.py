"""Headless tests for the Tkinter Canvas maze renderer."""

import importlib
import unittest
from unittest.mock import patch

from maze.generation import generate_maze
from maze.gui import renderer
from maze.gui.renderer import (
    GOAL_COLOR,
    GRID_COLOR,
    NORMAL_COLOR,
    START_COLOR,
    WALL_COLOR,
    WEIGHTED_COLOR,
    draw_maze,
)
from maze.maze import Maze


class FakeCanvas:
    """Record visible Canvas items and clear them when requested."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.deletions: list[str] = []
        self.configurations: list[dict[str, object]] = []
        self.rectangles: list[tuple[tuple[int, int, int, int], dict[str, object]]] = []
        self.texts: list[tuple[tuple[float, float], dict[str, object]]] = []

    def delete(self, tag: str) -> None:
        self.calls.append("delete")
        self.deletions.append(tag)
        if tag == "all":
            self.rectangles.clear()
            self.texts.clear()

    def configure(self, **options: object) -> None:
        self.calls.append("configure")
        self.configurations.append(options)

    def create_rectangle(
        self, x0: int, y0: int, x1: int, y1: int, **options: object
    ) -> None:
        self.calls.append("rectangle")
        self.rectangles.append(((x0, y0, x1, y1), options))

    def create_text(self, x: float, y: float, **options: object) -> None:
        self.calls.append("text")
        self.texts.append(((x, y), options))


class TestDrawMaze(unittest.TestCase):
    def assert_cell(
        self,
        canvas: FakeCanvas,
        position: tuple[int, int],
        *,
        fill: str,
        label: str | None = None,
        cell_size: int = 32,
    ) -> None:
        row, col = position
        x0, y0 = col * cell_size, row * cell_size
        bounds = (x0, y0, x0 + cell_size, y0 + cell_size)
        rectangles = [options for coords, options in canvas.rectangles if coords == bounds]
        self.assertEqual(len(rectangles), 1, f"rectangle at {position}")
        self.assertEqual(rectangles[0]["fill"], fill)
        self.assertEqual(rectangles[0]["outline"], GRID_COLOR)

        center = (x0 + cell_size / 2, y0 + cell_size / 2)
        labels = [options["text"] for coords, options in canvas.texts if coords == center]
        self.assertEqual(labels, [] if label is None else [label])

    def test_rejects_invalid_inputs_before_touching_canvas(self) -> None:
        for invalid in (None, object(), "maze", [], 3):
            with self.subTest(maze=invalid):
                canvas = FakeCanvas()
                with self.assertRaises(TypeError):
                    draw_maze(canvas, invalid)
                self.assertEqual(canvas.calls, [])

        for size, error in (
            (0, ValueError),
            (-1, ValueError),
            (1.5, TypeError),
            ("20", TypeError),
            (True, TypeError),
            (False, TypeError),
        ):
            with self.subTest(cell_size=size):
                canvas = FakeCanvas()
                with self.assertRaises(error):
                    draw_maze(canvas, Maze(2, 3), cell_size=size)
                self.assertEqual(canvas.calls, [])

    def test_rectangular_geometry_canvas_configuration_and_text_centers(self) -> None:
        canvas = FakeCanvas()

        self.assertIsNone(draw_maze(canvas, Maze(2, 3), cell_size=20))

        self.assertEqual(canvas.calls[:2], ["delete", "configure"])
        self.assertEqual(canvas.deletions, ["all"])
        self.assertEqual(
            canvas.configurations[-1],
            {"width": 60, "height": 40, "scrollregion": (0, 0, 60, 40)},
        )
        self.assertEqual(len(canvas.rectangles), 6)
        self.assert_cell(canvas, (1, 2), fill=GOAL_COLOR, label="G", cell_size=20)
        self.assert_cell(canvas, (0, 0), fill=START_COLOR, label="S", cell_size=20)
        self.assertIn(
            ((40, 20, 60, 40), {"fill": GOAL_COLOR, "outline": GRID_COLOR}),
            canvas.rectangles,
        )
        self.assertEqual(
            {(x, y): options["text"] for (x, y), options in canvas.texts},
            {(10, 10): "S", (50, 30): "G"},
        )

    def test_normal_wall_and_weighted_cell_styles(self) -> None:
        maze = Maze(3, 4)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 7)
        maze.set_cost((1, 2), 12)
        maze.set_cost((0, 2), 3)
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assert_cell(canvas, (0, 1), fill=NORMAL_COLOR)
        self.assert_cell(canvas, (1, 1), fill=WALL_COLOR)
        self.assert_cell(canvas, (1, 2), fill=WEIGHTED_COLOR, label="12")
        self.assert_cell(canvas, (0, 2), fill=WEIGHTED_COLOR, label="3")
        self.assert_cell(canvas, maze.start, fill=START_COLOR, label="S")
        self.assert_cell(canvas, maze.goal, fill=GOAL_COLOR, label="G")
        self.assertEqual(len(canvas.texts), 4)

    def test_shared_start_and_goal_are_drawn_once_with_stored_cost(self) -> None:
        maze = Maze(1, 1)
        maze.set_cost((0, 0), 11)
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assertEqual(len(canvas.rectangles), 1)
        self.assertEqual(len(canvas.texts), 1)
        self.assert_cell(canvas, (0, 0), fill=START_COLOR, label="S/G\n11")

    def test_weighted_start_and_goal_show_their_actual_costs(self) -> None:
        maze = Maze(2, 2)
        maze.set_cost(maze.start, 5)
        maze.set_cost(maze.goal, 17)
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assert_cell(canvas, maze.start, fill=START_COLOR, label="S\n5")
        self.assert_cell(canvas, maze.goal, fill=GOAL_COLOR, label="G\n17")

    def test_relocated_endpoints_use_their_current_coordinates(self) -> None:
        maze = Maze(4, 5)
        maze.set_endpoints((1, 2), (3, 0))
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assert_cell(canvas, (1, 2), fill=START_COLOR, label="S")
        self.assert_cell(canvas, (3, 0), fill=GOAL_COLOR, label="G")
        self.assert_cell(canvas, (0, 0), fill=NORMAL_COLOR)
        self.assert_cell(canvas, (3, 4), fill=NORMAL_COLOR)
        self.assertIn(
            ((80, 48), {"text": "S", "fill": renderer.ENDPOINT_TEXT_COLOR}),
            canvas.texts,
        )
        self.assertIn(
            ((16, 112), {"text": "G", "fill": renderer.ENDPOINT_TEXT_COLOR}),
            canvas.texts,
        )

    def test_small_and_rectangular_mazes(self) -> None:
        for rows, cols in ((1, 1), (1, 5), (5, 1), (2, 3), (3, 2), (5, 10), (10, 5)):
            with self.subTest(rows=rows, cols=cols):
                maze = Maze(rows, cols)
                canvas = FakeCanvas()
                draw_maze(canvas, maze, cell_size=7)

                self.assertEqual(len(canvas.rectangles), rows * cols)
                self.assertEqual(
                    canvas.configurations[-1],
                    {"width": cols * 7, "height": rows * 7,
                     "scrollregion": (0, 0, cols * 7, rows * 7)},
                )
                self.assert_cell(
                    canvas, maze.start, fill=START_COLOR,
                    label="S/G" if maze.start == maze.goal else "S", cell_size=7,
                )
                if maze.start != maze.goal:
                    self.assert_cell(canvas, maze.goal, fill=GOAL_COLOR, label="G", cell_size=7)

    def test_generated_unweighted_maze_matches_model_and_is_unchanged(self) -> None:
        maze = generate_maze(10, 10, wall_probability=0.4, seed=42)
        before_snapshot = maze.snapshot()
        before_json = maze.to_json()
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assertEqual(len(canvas.rectangles), 100)
        self.assertEqual(len(canvas.texts), 2)
        walls = []
        for row in range(maze.rows):
            for col in range(maze.cols):
                position = (row, col)
                cell = maze.get_cell(position)
                self.assertEqual(cell.cost, 1)
                if position == maze.start:
                    self.assert_cell(canvas, position, fill=START_COLOR, label="S")
                elif position == maze.goal:
                    self.assert_cell(canvas, position, fill=GOAL_COLOR, label="G")
                elif cell.is_wall:
                    walls.append(position)
                    self.assert_cell(canvas, position, fill=WALL_COLOR)
                else:
                    self.assert_cell(canvas, position, fill=NORMAL_COLOR)
        self.assertTrue(walls)
        self.assertEqual(maze.snapshot(), before_snapshot)
        self.assertEqual(maze.to_json(), before_json)

    def test_generated_weighted_maze_shows_actual_costs(self) -> None:
        maze = generate_maze(
            10, 10, wall_probability=0.3, weighted_probability=0.5,
            max_cost=9, seed=42,
        )
        before_snapshot = maze.snapshot()
        before_json = maze.to_json()
        canvas = FakeCanvas()

        draw_maze(canvas, maze)

        self.assertEqual(len(canvas.rectangles), 100)
        weighted = []
        for row in range(maze.rows):
            for col in range(maze.cols):
                position = (row, col)
                cell = maze.get_cell(position)
                if position == maze.start or position == maze.goal:
                    marker = "S" if position == maze.start else "G"
                    label = f"{marker}\n{cell.cost}" if cell.cost > 1 else marker
                    color = START_COLOR if position == maze.start else GOAL_COLOR
                    self.assert_cell(canvas, position, fill=color, label=label)
                elif cell.is_wall:
                    self.assert_cell(canvas, position, fill=WALL_COLOR)
                elif cell.cost > 1:
                    weighted.append(position)
                    self.assert_cell(canvas, position, fill=WEIGHTED_COLOR, label=str(cell.cost))
                else:
                    self.assert_cell(canvas, position, fill=NORMAL_COLOR)
        self.assertTrue(weighted)
        self.assertEqual(maze.snapshot(), before_snapshot)
        self.assertEqual(maze.to_json(), before_json)

    def test_redrawing_replaces_items_after_state_changes_and_resize(self) -> None:
        maze = Maze(3, 3)
        canvas = FakeCanvas()
        draw_maze(canvas, maze)

        maze.set_wall((1, 1))
        maze.set_cost((0, 1), 8)
        maze.set_cost((2, 2), 9)
        maze.set_endpoints((0, 2), (2, 0))
        draw_maze(canvas, maze)

        self.assertEqual(canvas.deletions, ["all", "all"])
        self.assertEqual(len(canvas.rectangles), 9)
        self.assert_cell(canvas, (1, 1), fill=WALL_COLOR)
        self.assert_cell(canvas, (0, 1), fill=WEIGHTED_COLOR, label="8")
        self.assert_cell(canvas, (0, 2), fill=START_COLOR, label="S")
        self.assert_cell(canvas, (2, 0), fill=GOAL_COLOR, label="G")
        self.assert_cell(canvas, (0, 0), fill=NORMAL_COLOR)
        self.assert_cell(canvas, (2, 2), fill=WEIGHTED_COLOR, label="9")

        draw_maze(canvas, Maze(1, 2))

        self.assertEqual(canvas.deletions, ["all", "all", "all"])
        self.assertEqual(len(canvas.rectangles), 2)
        self.assertEqual(len(canvas.texts), 2)
        self.assertEqual(
            canvas.configurations[-1],
            {"width": 64, "height": 32, "scrollregion": (0, 0, 64, 32)},
        )
        self.assert_cell(canvas, (0, 0), fill=START_COLOR, label="S")
        self.assert_cell(canvas, (0, 1), fill=GOAL_COLOR, label="G")

    def test_rendering_preserves_dimensions_endpoints_cells_snapshot_and_json(self) -> None:
        maze = Maze(3, 4)
        maze.set_wall((1, 1))
        maze.set_cost((1, 1), 13)
        maze.set_cost((0, 2), 4)
        maze.set_endpoints((0, 1), (2, 0))
        maze.set_cost(maze.start, 6)
        maze.set_cost(maze.goal, 7)
        before = (maze.rows, maze.cols, maze.start, maze.goal, maze.snapshot(), maze.to_json())
        grid = maze.grid
        rows = tuple(maze.grid)
        cells = tuple(tuple(row) for row in maze.grid)

        draw_maze(FakeCanvas(), maze)

        self.assertEqual(
            (maze.rows, maze.cols, maze.start, maze.goal, maze.snapshot(), maze.to_json()),
            before,
        )
        self.assertIs(maze.grid, grid)
        for row, original_row, original_cells in zip(maze.grid, rows, cells):
            self.assertIs(row, original_row)
            for cell, original_cell in zip(row, original_cells):
                self.assertIs(cell, original_cell)

    def test_renderer_import_does_not_require_tkinter(self) -> None:
        with patch.dict("sys.modules", {"tkinter": None}):
            importlib.reload(renderer)

        canvas = FakeCanvas()
        draw_maze(canvas, Maze(1, 1))
        self.assert_cell(canvas, (0, 0), fill=START_COLOR, label="S/G")


if __name__ == "__main__":
    unittest.main()
