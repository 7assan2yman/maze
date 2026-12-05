"""Headless tests for the Tkinter Canvas maze renderer."""

import importlib
import unittest
from unittest.mock import patch

from maze.generation import generate_maze
from maze.gui import renderer
from maze.gui.renderer import (
    DISCOVERED_COLOR,
    EXPANDED_COLOR,
    GOAL_COLOR,
    GOAL_FOUND_COLOR,
    GRID_COLOR,
    NORMAL_COLOR,
    PATH_COLOR,
    PATH_TAG,
    SEARCH_TAG,
    START_COLOR,
    WALL_COLOR,
    WEIGHTED_COLOR,
    draw_maze,
    draw_search_event,
    draw_solution_path,
)
from maze.maze import Maze
from maze.search.events import SearchEvent, SearchEventType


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
        else:
            self.rectangles[:] = [
                item for item in self.rectangles if not self._has_tag(item, tag)
            ]

    @staticmethod
    def _has_tag(
        item: tuple[tuple[int, int, int, int], dict[str, object]], tag: str,
    ) -> bool:
        tags = item[1].get("tags", ())
        return tag in (tags if isinstance(tags, tuple) else (tags,))

    @property
    def path_rectangles(
        self,
    ) -> list[tuple[tuple[int, int, int, int], dict[str, object]]]:
        return [item for item in self.rectangles if self._has_tag(item, PATH_TAG)]

    @property
    def exploration_rectangles(
        self,
    ) -> list[tuple[tuple[int, int, int, int], dict[str, object]]]:
        return [item for item in self.rectangles if self._has_tag(item, SEARCH_TAG)]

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


class TestDrawSolutionPath(unittest.TestCase):
    def test_rectangular_path_preserves_cells_labels_scroll_region_and_maze(self) -> None:
        maze = Maze(4, 5)
        maze.set_endpoints((1, 2), (3, 0))
        maze.set_cost(maze.start, 5)
        maze.set_cost((1, 1), 12)
        maze.set_cost(maze.goal, 7)
        maze.set_wall((0, 4))
        path = ((1, 2), (1, 1), (2, 1), (3, 1), (3, 0))
        canvas = FakeCanvas()
        draw_maze(canvas, maze, cell_size=20)
        base_rectangles = list(canvas.rectangles)
        base_texts = list(canvas.texts)
        configurations = list(canvas.configurations)
        before = (maze.snapshot(), maze.to_json())

        self.assertIsNone(draw_solution_path(canvas, maze, path, cell_size=20))

        self.assertEqual(
            [bounds for bounds, _ in canvas.path_rectangles],
            [
                (43, 23, 57, 37), (23, 23, 37, 37), (23, 43, 37, 57),
                (23, 63, 37, 77), (3, 63, 17, 77),
            ],
        )
        self.assertTrue(
            all(
                options == {
                    "fill": "", "outline": PATH_COLOR, "width": 2,
                    "tags": PATH_TAG,
                }
                for _, options in canvas.path_rectangles
            )
        )
        self.assertEqual(canvas.rectangles[:maze.rows * maze.cols], base_rectangles)
        self.assertEqual(canvas.texts, base_texts)
        self.assertIn(
            ((50, 30), {"text": "S\n5", "fill": renderer.ENDPOINT_TEXT_COLOR}),
            canvas.texts,
        )
        self.assertIn(
            ((10, 70), {"text": "G\n7", "fill": renderer.ENDPOINT_TEXT_COLOR}),
            canvas.texts,
        )
        self.assertIn(((30, 30), {"text": "12", "fill": renderer.TEXT_COLOR}), canvas.texts)
        self.assertEqual(canvas.configurations, configurations)
        self.assertEqual(configurations[-1]["scrollregion"], (0, 0, 100, 80))
        self.assertEqual(canvas.deletions, ["all", PATH_TAG])
        self.assertEqual((maze.snapshot(), maze.to_json()), before)

    def test_replacement_and_empty_path_keep_base_drawing(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        first = ((0, 0), (0, 1), (0, 2))
        second = ((0, 0), (1, 0), (1, 1), (1, 2), (0, 2))
        canvas = FakeCanvas()
        draw_maze(canvas, maze)
        base_rectangles = list(canvas.rectangles)
        base_texts = list(canvas.texts)

        draw_solution_path(canvas, maze, first)
        self.assertEqual(len(canvas.path_rectangles), 3)
        draw_solution_path(canvas, maze, second)
        self.assertEqual(len(canvas.path_rectangles), 5)
        self.assertEqual(
            [bounds for bounds, _ in canvas.path_rectangles],
            [
                (3, 3, 29, 29), (3, 35, 29, 61), (35, 35, 61, 61),
                (67, 35, 93, 61), (67, 3, 93, 29),
            ],
        )
        self.assertEqual(canvas.rectangles[:6], base_rectangles)
        self.assertEqual(canvas.texts, base_texts)
        self.assertIn(((48, 16), {"text": "9", "fill": renderer.TEXT_COLOR}), canvas.texts)
        self.assertEqual(canvas.deletions, ["all", PATH_TAG, PATH_TAG])

        draw_solution_path(canvas, maze, ())
        self.assertEqual(canvas.path_rectangles, [])
        self.assertEqual(canvas.rectangles, base_rectangles)
        self.assertEqual(canvas.texts, base_texts)
        self.assertEqual(canvas.deletions, ["all", PATH_TAG, PATH_TAG, PATH_TAG])

    def test_redrawing_maze_clears_previous_path_overlay(self) -> None:
        canvas = FakeCanvas()
        maze = Maze(1, 2)
        draw_maze(canvas, maze)
        draw_solution_path(canvas, maze, (maze.start, maze.goal))
        self.assertEqual(len(canvas.path_rectangles), 2)

        draw_maze(canvas, Maze(1, 1))

        self.assertEqual(canvas.path_rectangles, [])
        self.assertEqual(len(canvas.rectangles), 1)
        self.assertEqual(canvas.texts[0][1]["text"], "S/G")
        self.assertEqual(canvas.deletions, ["all", PATH_TAG, "all"])

    def test_single_cell_path_keeps_shared_endpoint_label(self) -> None:
        maze = Maze(1, 1)
        maze.set_cost((0, 0), 11)
        canvas = FakeCanvas()
        draw_maze(canvas, maze, cell_size=7)

        draw_solution_path(canvas, maze, ((0, 0),), cell_size=7)

        self.assertEqual(len(canvas.path_rectangles), 1)
        self.assertEqual(canvas.path_rectangles[0][0], (1, 1, 6, 6))
        self.assertEqual(canvas.texts[0][1]["text"], "S/G\n11")

    def test_invalid_paths_leave_existing_overlay_unchanged(self) -> None:
        maze = Maze(3, 3)
        maze.set_wall((1, 1))
        canvas = FakeCanvas()
        draw_maze(canvas, maze)
        draw_solution_path(canvas, maze, ((0, 0), (0, 1), (0, 2), (1, 2), (2, 2)))
        previous = (
            list(canvas.calls), list(canvas.deletions), list(canvas.rectangles),
            list(canvas.texts), list(canvas.configurations),
        )
        cases = (
            ([(0, 0)], TypeError),
            (([0, 0],), TypeError),
            (((True, 0),), TypeError),
            (((0, 0), (0, 3), (2, 2)), ValueError),
            (((0, 0), (1, 1), (2, 2)), ValueError),
            (((0, 0), (0, 2), (1, 2), (2, 2)), ValueError),
            (((0, 1), (0, 2), (1, 2), (2, 2)), ValueError),
            (((0, 0), (0, 1), (0, 2)), ValueError),
        )
        for path, error in cases:
            with self.subTest(path=path):
                with self.assertRaises(error):
                    draw_solution_path(canvas, maze, path)
                self.assertEqual(
                    (
                        canvas.calls, canvas.deletions, canvas.rectangles,
                        canvas.texts, canvas.configurations,
                    ),
                    previous,
                )

    def test_invalid_maze_and_cell_size_do_not_touch_canvas(self) -> None:
        canvas = FakeCanvas()
        for maze, size, error in (
            (None, 32, TypeError),
            (Maze(1, 1), 0, ValueError),
            (Maze(1, 1), -1, ValueError),
            (Maze(1, 1), 1.5, TypeError),
            (Maze(1, 1), "32", TypeError),
            (Maze(1, 1), True, TypeError),
        ):
            with self.subTest(maze=maze, cell_size=size):
                with self.assertRaises(error):
                    draw_solution_path(canvas, maze, (), cell_size=size)
                self.assertEqual(canvas.calls, [])


class TestDrawSearchEvent(unittest.TestCase):
    def test_discovered_expanded_and_goal_outlines_preserve_maze_and_path(self) -> None:
        maze = Maze(2, 3)
        maze.set_cost((0, 1), 12)
        maze.set_cost(maze.goal, 7)
        maze.set_wall((1, 1))
        path = ((0, 0), (0, 1), (0, 2), (1, 2))
        canvas = FakeCanvas()
        draw_maze(canvas, maze, cell_size=20)
        draw_solution_path(canvas, maze, path, cell_size=20)
        base_rectangles = list(canvas.rectangles[:maze.rows * maze.cols])
        path_rectangles = list(canvas.path_rectangles)
        labels = list(canvas.texts)
        configurations = list(canvas.configurations)
        before = (maze.snapshot(), maze.to_json())

        discovered = SearchEvent(SearchEventType.DISCOVERED, (0, 1))
        expanded = SearchEvent(SearchEventType.EXPANDED, (0, 1))
        goal = SearchEvent(SearchEventType.GOAL_FOUND, maze.goal)
        self.assertIsNone(draw_search_event(canvas, maze, discovered, cell_size=20))
        self.assertEqual(
            canvas.exploration_rectangles,
            [((23, 3, 37, 17), {
                "fill": "", "outline": DISCOVERED_COLOR, "width": 2,
                "tags": (SEARCH_TAG, "search-cell-0-1"),
            })],
        )

        draw_search_event(canvas, maze, expanded, cell_size=20)
        self.assertEqual(len(canvas.exploration_rectangles), 1)
        self.assertEqual(canvas.exploration_rectangles[0][1]["outline"], EXPANDED_COLOR)
        draw_search_event(canvas, maze, goal, cell_size=20)
        draw_search_event(canvas, maze, goal, cell_size=20)
        self.assertEqual(len(canvas.exploration_rectangles), 2)
        self.assertEqual(
            canvas.exploration_rectangles[-1],
            ((43, 23, 57, 37), {
                "fill": "", "outline": GOAL_FOUND_COLOR, "width": 2,
                "tags": (SEARCH_TAG, "search-cell-1-2"),
            }),
        )
        self.assertEqual(canvas.rectangles[:maze.rows * maze.cols], base_rectangles)
        self.assertEqual(canvas.path_rectangles, path_rectangles)
        self.assertEqual(canvas.texts, labels)
        self.assertIn(((30, 10), {"text": "12", "fill": renderer.TEXT_COLOR}), labels)
        self.assertIn(((10, 10), {"text": "S", "fill": renderer.ENDPOINT_TEXT_COLOR}), labels)
        self.assertIn(
            ((50, 30), {"text": "G\n7", "fill": renderer.ENDPOINT_TEXT_COLOR}),
            labels,
        )
        self.assertEqual(canvas.configurations, configurations)
        self.assertEqual(configurations[-1]["scrollregion"], (0, 0, 60, 40))
        self.assertEqual((maze.snapshot(), maze.to_json()), before)

        canvas.delete(SEARCH_TAG)
        self.assertEqual(canvas.exploration_rectangles, [])
        self.assertEqual(canvas.path_rectangles, path_rectangles)
        self.assertEqual(canvas.rectangles[:maze.rows * maze.cols], base_rectangles)

    def test_repeated_start_event_replaces_its_indicator(self) -> None:
        maze = Maze(1, 1)
        canvas = FakeCanvas()
        draw_maze(canvas, maze)
        discovered = SearchEvent(SearchEventType.DISCOVERED, (0, 0))
        expanded = SearchEvent(SearchEventType.EXPANDED, (0, 0))

        draw_search_event(canvas, maze, discovered)
        draw_search_event(canvas, maze, discovered)
        self.assertEqual(len(canvas.exploration_rectangles), 1)
        draw_search_event(canvas, maze, expanded)
        self.assertEqual(len(canvas.exploration_rectangles), 1)
        self.assertEqual(canvas.exploration_rectangles[0][1]["outline"], EXPANDED_COLOR)
        self.assertEqual(canvas.texts[0][1]["text"], "S/G")

    def test_invalid_events_do_not_change_existing_items(self) -> None:
        maze = Maze(2, 3)
        maze.set_wall((1, 1))
        canvas = FakeCanvas()
        draw_maze(canvas, maze)
        draw_search_event(
            canvas, maze, SearchEvent(SearchEventType.DISCOVERED, maze.start)
        )
        before = (
            list(canvas.calls), list(canvas.deletions), list(canvas.rectangles),
            list(canvas.texts), list(canvas.configurations),
        )
        cases = (
            (None, SearchEvent(SearchEventType.DISCOVERED, (0, 0)), 32, TypeError),
            (maze, object(), 32, TypeError),
            (maze, SearchEvent(SearchEventType.DISCOVERED, (0, 3)), 32, ValueError),
            (maze, SearchEvent(SearchEventType.EXPANDED, (1, 1)), 32, ValueError),
            (maze, SearchEvent(SearchEventType.GOAL_FOUND, (0, 0)), 32, ValueError),
            (maze, SearchEvent(SearchEventType.DISCOVERED, (0, 0)), 0, ValueError),
            (maze, SearchEvent(SearchEventType.DISCOVERED, (0, 0)), True, TypeError),
        )
        for candidate_maze, event, cell_size, error in cases:
            with self.subTest(event=event, cell_size=cell_size):
                with self.assertRaises(error):
                    draw_search_event(canvas, candidate_maze, event, cell_size=cell_size)
                self.assertEqual(
                    (
                        canvas.calls, canvas.deletions, canvas.rectangles,
                        canvas.texts, canvas.configurations,
                    ),
                    before,
                )


if __name__ == "__main__":
    unittest.main()
