"""Headless tests for maze generation controls and window behavior."""

import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, call, patch

import maze.app as app
import maze.gui.window as window
from maze.generation import generate_maze
from maze.gui.renderer import draw_maze
from maze.maze import Maze


DEFAULT_VALUES = {
    "Rows": "15",
    "Columns": "20",
    "Wall probability": "0.3",
    "Weight probability": "0.25",
    "Maximum cost": "9",
    "Seed (optional)": "",
}


class FakeWidget:
    def __init__(self, parent: object) -> None:
        self.parent = parent

    def grid(self, **options: object) -> None:
        pass


class FakeEntry(FakeWidget):
    def __init__(self, parent: object) -> None:
        super().__init__(parent)
        self.value = ""

    def insert(self, index: int, value: str) -> None:
        self.value = self.value[:index] + value + self.value[index:]

    def get(self) -> str:
        return self.value


class FakeLabel(FakeWidget):
    def __init__(self, parent: object, *, text: str) -> None:
        super().__init__(parent)
        self.text = text

    def configure(self, *, text: str) -> None:
        self.text = text


class FakeButton(FakeWidget):
    def __init__(self, parent: object, *, text: str, command: object) -> None:
        super().__init__(parent)
        self.text = text
        self.command = command

    def invoke(self) -> None:
        self.command()


class TestLaunchWindow(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Mock()
        self.controls = Mock()
        self.canvas_frame = Mock()
        self.canvas = Mock()
        self.vertical_scrollbar = Mock()
        self.horizontal_scrollbar = Mock()
        self.entries: dict[str, FakeEntry] = {}
        self.labels: list[FakeLabel] = []
        self.buttons: list[FakeButton] = []

        self.tk = ModuleType("tkinter")
        self.tk.Tk = Mock(return_value=self.root)
        self.tk.Frame = Mock(side_effect=(self.controls, self.canvas_frame))
        self.tk.Label = Mock(side_effect=self._make_label)
        self.tk.Entry = Mock(side_effect=self._make_entry)
        self.tk.Button = Mock(side_effect=self._make_button)
        self.tk.Canvas = Mock(return_value=self.canvas)
        self.tk.Scrollbar = Mock(
            side_effect=(self.vertical_scrollbar, self.horizontal_scrollbar)
        )
        tkinter_patch = patch.dict(sys.modules, {"tkinter": self.tk})
        tkinter_patch.start()
        self.addCleanup(tkinter_patch.stop)

    def _make_label(self, parent: object, **options: object) -> FakeLabel:
        label = FakeLabel(parent, text=options["text"])
        self.labels.append(label)
        return label

    def _make_entry(self, parent: object, **options: object) -> FakeEntry:
        entry = FakeEntry(parent)
        self.entries[self.labels[-1].text.removesuffix(":")] = entry
        return entry

    def _make_button(self, parent: object, **options: object) -> FakeButton:
        button = FakeButton(parent, text=options["text"], command=options["command"])
        self.buttons.append(button)
        return button

    @property
    def button(self) -> FakeButton:
        return self.buttons[0]

    @property
    def error_text(self) -> str:
        return self.labels[-1].text

    def test_initial_controls_generate_and_draw_one_maze(self) -> None:
        maze = Maze(2, 3)
        before = maze.to_json()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            self.assertIsNone(window.launch_window())

        self.tk.Tk.assert_called_once_with()
        self.root.title.assert_called_once_with("Maze Pathfinding")
        self.assertEqual(self.tk.Frame.call_args_list, [call(self.root)] * 2)
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)
        self.canvas_frame.pack.assert_called_once_with(padx=12, pady=12)
        self.canvas.grid.assert_called_once_with(row=0, column=0, sticky="nsew")
        self.assertEqual(
            {name: entry.get() for name, entry in self.entries.items()},
            DEFAULT_VALUES,
        )
        self.assertEqual(
            [label.text for label in self.labels[:-1]],
            [f"{name}:" for name in DEFAULT_VALUES],
        )
        self.assertEqual(self.error_text, "")
        self.assertEqual(len(self.buttons), 1)
        self.assertEqual(self.button.text, "Generate New Maze")
        self.assertIs(self.button.parent, self.controls)
        generate.assert_called_once_with(
            15, 20, wall_probability=0.3, weighted_probability=0.25,
            max_cost=9, seed=None,
        )
        draw.assert_called_once_with(self.canvas, maze, cell_size=window.CELL_SIZE)
        self.assertIs(draw.call_args.args[1], maze)
        self.canvas.configure.assert_any_call(width=96, height=64)
        self.canvas.xview_moveto.assert_called_once_with(0)
        self.canvas.yview_moveto.assert_called_once_with(0)
        self.root.mainloop.assert_called_once_with()
        self.assertEqual(maze.to_json(), before)

    def test_regeneration_parses_all_changed_settings_and_reuses_canvas(self) -> None:
        initial, replacement = Maze(2, 3), Maze(4, 6)
        with (
            patch.object(window, "generate_maze", side_effect=(initial, replacement)) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            window.launch_window()
            updated = {
                "Rows": " 4 ",
                "Columns": " 6 ",
                "Wall probability": " 0.6 ",
                "Weight probability": " 0.75 ",
                "Maximum cost": " 20 ",
                "Seed (optional)": " -1 ",
            }
            for name, value in updated.items():
                self.entries[name].value = value
            self.button.invoke()

        self.assertEqual(generate.call_count, 2)
        self.assertEqual(
            generate.call_args,
            call(4, 6, wall_probability=0.6, weighted_probability=0.75,
                 max_cost=20, seed=-1),
        )
        self.assertEqual(
            draw.call_args_list,
            [
                call(self.canvas, initial, cell_size=window.CELL_SIZE),
                call(self.canvas, replacement, cell_size=window.CELL_SIZE),
            ],
        )
        self.assertEqual({name: entry.get() for name, entry in self.entries.items()}, updated)
        self.assertEqual(self.error_text, "")
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)
        self.root.mainloop.assert_called_once_with()

    def test_each_setting_changes_independently(self) -> None:
        defaults = dict(wall_probability=0.3, weighted_probability=0.25, max_cost=9, seed=None)
        cases = (
            ("Rows", "21", (21, 20), {}),
            ("Columns", "7", (15, 7), {}),
            ("Wall probability", "0.6", (15, 20), {"wall_probability": 0.6}),
            ("Weight probability", "0.5", (15, 20), {"weighted_probability": 0.5}),
            ("Maximum cost", "20", (15, 20), {"max_cost": 20}),
            ("Seed (optional)", "42", (15, 20), {"seed": 42}),
        )
        with (
            patch.object(window, "generate_maze", return_value=Maze(1, 1)) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            window.launch_window()
            for name, value, dimensions, changed in cases:
                with self.subTest(field=name):
                    self.entries[name].value = value
                    self.button.invoke()
                    self.assertEqual(generate.call_args, call(*dimensions, **(defaults | changed)))
                    self.entries[name].value = DEFAULT_VALUES[name]

        self.assertEqual(generate.call_count, 1 + len(cases))
        self.assertEqual(draw.call_count, 1 + len(cases))

    def test_seed_parsing_and_invalid_seed(self) -> None:
        with (
            patch.object(window, "generate_maze", return_value=Maze(1, 1)) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            window.launch_window()
            for text, expected in (("   ", None), ("42", 42), ("0", 0), ("-1", -1)):
                with self.subTest(seed=text):
                    self.entries["Seed (optional)"].value = text
                    self.button.invoke()
                    self.assertEqual(generate.call_args.kwargs["seed"], expected)

            before_calls = (generate.call_count, draw.call_count)
            self.entries["Seed (optional)"].value = "abc"
            self.button.invoke()
            self.assertEqual((generate.call_count, draw.call_count), before_calls)
            self.assertEqual(self.error_text, "Seed must be an integer or left blank.")
            self.assertEqual(self.entries["Seed (optional)"].get(), "abc")

    def test_fixed_seed_reproduces_walls_and_costs(self) -> None:
        with patch.object(window, "draw_maze") as draw:
            window.launch_window()
            self.entries["Rows"].value = "6"
            self.entries["Columns"].value = "7"
            self.entries["Weight probability"].value = "0.5"
            self.entries["Seed (optional)"].value = "42"
            self.button.invoke()
            self.button.invoke()

        first = draw.call_args_list[-2].args[1]
        second = draw.call_args_list[-1].args[1]
        self.assertIsNot(first, second)
        self.assertEqual(first.to_json(), second.to_json())
        self.assertEqual(first.to_json(), generate_maze(
            6, 7, wall_probability=0.3, weighted_probability=0.5,
            max_cost=9, seed=42,
        ).to_json())

    def test_probability_boundaries_and_weight_selection(self) -> None:
        with (
            patch.object(window, "generate_maze", wraps=generate_maze) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            window.launch_window()
            for name, parameter in (
                ("Wall probability", "wall_probability"),
                ("Weight probability", "weighted_probability"),
            ):
                for value in ("0", "0.0", "1", "1.0"):
                    with self.subTest(field=name, value=value):
                        self.entries[name].value = value
                        self.button.invoke()
                        self.assertEqual(generate.call_args.kwargs[parameter], float(value))
                        self.assertEqual(self.error_text, "")
                        maze = draw.call_args.args[1]
                        if name == "Weight probability":
                            eligible = [
                                cell
                                for row_index, row in enumerate(maze.grid)
                                for col_index, cell in enumerate(row)
                                if (row_index, col_index) != maze.start and not cell.is_wall
                            ]
                            self.assertTrue(eligible)
                            if float(value) == 0:
                                self.assertTrue(all(cell.cost == 1 for cell in eligible))
                            else:
                                self.assertTrue(all(cell.cost > 1 for cell in eligible))
                self.entries[name].value = DEFAULT_VALUES[name]

    def test_invalid_probabilities_leave_canvas_unchanged(self) -> None:
        with (
            patch.object(window, "generate_maze", wraps=generate_maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            window.launch_window()
            for name in ("Wall probability", "Weight probability"):
                for value in ("-0.1", "1.1", "abc", "NaN", "Infinity"):
                    with self.subTest(field=name, value=value):
                        self.entries[name].value = value
                        before_draw = draw.call_count
                        before_canvas = list(self.canvas.mock_calls)
                        before_generate = generate.call_count
                        self.button.invoke()
                        self.assertEqual(draw.call_count, before_draw)
                        self.assertEqual(self.canvas.mock_calls, before_canvas)
                        self.assertEqual(
                            self.error_text, f"{name} must be between 0 and 1."
                        )
                        self.assertEqual(self.entries[name].get(), value)
                        self.assertEqual(
                            generate.call_count,
                            before_generate if value == "abc" else before_generate + 1,
                        )
                self.entries[name].value = DEFAULT_VALUES[name]

    def test_invalid_dimensions_and_cost_leave_canvas_unchanged(self) -> None:
        cases = (
            ("Rows", "0", "Rows must be a positive integer."),
            ("Rows", "-5", "Rows must be a positive integer."),
            ("Rows", "2.5", "Rows must be a positive integer."),
            ("Columns", "abc", "Columns must be a positive integer."),
            ("Columns", "0", "Columns must be a positive integer."),
            ("Maximum cost", "1", "Maximum cost must be at least 2."),
            ("Maximum cost", "-1", "Maximum cost must be at least 2."),
            ("Maximum cost", "3.5", "Maximum cost must be an integer."),
        )
        with (
            patch.object(window, "generate_maze", wraps=generate_maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            window.launch_window()
            for name, value, message in cases:
                with self.subTest(field=name, value=value):
                    self.entries[name].value = value
                    before_generate = generate.call_count
                    before_draw = draw.call_count
                    before_canvas = list(self.canvas.mock_calls)
                    self.button.invoke()
                    self.assertEqual(
                        generate.call_count,
                        before_generate + (value in {"0", "-5", "1", "-1"}),
                    )
                    self.assertEqual(draw.call_count, before_draw)
                    self.assertEqual(self.canvas.mock_calls, before_canvas)
                    self.assertEqual(self.error_text, message)
                    self.assertEqual(self.entries[name].get(), value)
                    self.entries[name].value = DEFAULT_VALUES[name]

    def test_repeated_regeneration_recovers_after_error_and_resizes_canvas(self) -> None:
        initial, second, third = Maze(2, 3), Maze(3, 2), Maze(1, 4)
        with (
            patch.object(window, "generate_maze", side_effect=(initial, second, third)) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            window.launch_window()
            self.entries["Rows"].value = "3"
            self.entries["Columns"].value = "2"
            self.button.invoke()
            self.assertEqual(self.canvas.configure.call_args.kwargs["width"], 64)
            self.assertEqual(self.canvas.configure.call_args.kwargs["height"], 96)

            self.entries["Seed (optional)"].value = "bad"
            before_canvas = list(self.canvas.mock_calls)
            self.button.invoke()
            self.assertEqual(self.error_text, "Seed must be an integer or left blank.")
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(generate.call_count, 2)

            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "4"
            self.entries["Seed (optional)"].value = "0"
            self.button.invoke()

        self.assertEqual(generate.call_count, 3)
        self.assertEqual(draw.call_args_list, [
            call(self.canvas, initial, cell_size=window.CELL_SIZE),
            call(self.canvas, second, cell_size=window.CELL_SIZE),
            call(self.canvas, third, cell_size=window.CELL_SIZE),
        ])
        self.assertEqual(self.canvas.delete.call_args_list, [call("all")] * 3)
        self.assertEqual(self.canvas.xview_moveto.call_args_list, [call(0)] * 3)
        self.assertEqual(self.canvas.yview_moveto.call_args_list, [call(0)] * 3)
        self.assertEqual(self.canvas.configure.call_args.kwargs["width"], 128)
        self.assertEqual(self.canvas.configure.call_args.kwargs["height"], 32)
        self.assertEqual(self.error_text, "")
        self.assertEqual(self.entries["Seed (optional)"].get(), "0")
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)
        self.root.mainloop.assert_called_once_with()

    def test_cell_limit_accepts_boundary_and_rejects_oversized_requests(self) -> None:
        with (
            patch.object(window, "generate_maze", return_value=Maze(1, 1)) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            window.launch_window()
            for rows, cols in ((50, 50), (25, 100)):
                with self.subTest(rows=rows, cols=cols):
                    self.entries["Rows"].value = str(rows)
                    self.entries["Columns"].value = str(cols)
                    before = generate.call_count
                    self.button.invoke()
                    self.assertEqual(generate.call_count, before + 1)
                    self.assertEqual(generate.call_args.args, (rows, cols))
                    self.assertEqual(draw.call_count, before + 1)
                    self.assertEqual(self.error_text, "")

            for rows, cols in ((51, 50), (100, 100), (10000, 10000)):
                with self.subTest(rows=rows, cols=cols):
                    self.entries["Rows"].value = str(rows)
                    self.entries["Columns"].value = str(cols)
                    before_generate = generate.call_count
                    before_draw = draw.call_count
                    before_canvas = list(self.canvas.mock_calls)
                    self.button.invoke()
                    self.assertEqual(generate.call_count, before_generate)
                    self.assertEqual(draw.call_count, before_draw)
                    self.assertEqual(self.canvas.mock_calls, before_canvas)
                    self.assertEqual(
                        self.error_text, "Maze is too large. Maximum: 2500 cells."
                    )
                    self.assertEqual(self.entries["Rows"].get(), str(rows))
                    self.assertEqual(self.entries["Columns"].get(), str(cols))

    def test_scrollbars_are_wired_once_and_reused(self) -> None:
        with (
            patch.object(window, "generate_maze", return_value=Maze(2, 3)),
            patch.object(window, "draw_maze"),
        ):
            window.launch_window()
            self.button.invoke()

        self.assertEqual(self.tk.Scrollbar.call_args_list, [
            call(self.canvas_frame, orient="vertical", command=self.canvas.yview),
            call(self.canvas_frame, orient="horizontal", command=self.canvas.xview),
        ])
        self.vertical_scrollbar.grid.assert_called_once_with(
            row=0, column=1, sticky="ns"
        )
        self.horizontal_scrollbar.grid.assert_called_once_with(
            row=1, column=0, sticky="ew"
        )
        self.canvas.configure.assert_any_call(
            yscrollcommand=self.vertical_scrollbar.set,
            xscrollcommand=self.horizontal_scrollbar.set,
        )
        self.canvas_frame.grid_rowconfigure.assert_called_once_with(0, weight=1)
        self.canvas_frame.grid_columnconfigure.assert_called_once_with(0, weight=1)
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)

    def test_viewports_are_bounded_and_scroll_regions_cover_full_mazes(self) -> None:
        with (
            patch.object(
                window, "generate_maze",
                side_effect=lambda rows, cols, **kwargs: Maze(rows, cols),
            ),
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            window.launch_window()
            for rows, cols, full, visible in (
                (10, 10, (320, 320), (320, 320)),
                (15, 20, (640, 480), (640, 480)),
                (20, 30, (960, 640), (800, 600)),
                (40, 40, (1280, 1280), (800, 600)),
                (50, 50, (1600, 1600), (800, 600)),
                (10, 10, (320, 320), (320, 320)),
            ):
                with self.subTest(rows=rows, cols=cols):
                    self.entries["Rows"].value = str(rows)
                    self.entries["Columns"].value = str(cols)
                    self.button.invoke()
                    self.assertEqual(self.error_text, "")
                    self.assertEqual(
                        self.canvas.configure.call_args_list[-2],
                        call(
                            width=full[0], height=full[1],
                            scrollregion=(0, 0, full[0], full[1]),
                        ),
                    )
                    self.assertEqual(
                        self.canvas.configure.call_args_list[-1],
                        call(width=visible[0], height=visible[1]),
                    )
                    self.assertEqual(draw.call_args.args[1].rows, rows)
                    self.assertEqual(draw.call_args.args[1].cols, cols)
                    self.assertEqual(draw.call_args.kwargs, {"cell_size": 32})

    def test_oversized_failure_preserves_scroll_then_valid_input_recovers(self) -> None:
        position = {"x": 0.0, "y": 0.0}
        self.canvas.xview_moveto.side_effect = lambda fraction: position.__setitem__(
            "x", fraction
        )
        self.canvas.yview_moveto.side_effect = lambda fraction: position.__setitem__(
            "y", fraction
        )
        initial, replacement = Maze(2, 3), Maze(3, 4)
        with (
            patch.object(window, "generate_maze", side_effect=(initial, replacement)) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            window.launch_window()
            self.canvas.xview_moveto(0.4)
            self.canvas.yview_moveto(0.6)
            before_canvas = list(self.canvas.mock_calls)

            self.entries["Rows"].value = "51"
            self.entries["Columns"].value = "50"
            self.button.invoke()
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(position, {"x": 0.4, "y": 0.6})
            self.assertEqual(self.error_text, "Maze is too large. Maximum: 2500 cells.")
            self.assertEqual(self.entries["Rows"].get(), "51")
            self.assertEqual(self.entries["Columns"].get(), "50")

            self.entries["Rows"].value = "3"
            self.entries["Columns"].value = "4"
            self.button.invoke()

        self.assertEqual(generate.call_count, 2)
        self.assertEqual(draw.call_args_list, [
            call(self.canvas, initial, cell_size=32),
            call(self.canvas, replacement, cell_size=32),
        ])
        self.assertEqual(self.canvas.delete.call_args_list, [call("all")] * 2)
        self.assertEqual(self.canvas.configure.call_args.kwargs, {"width": 128, "height": 96})
        self.assertEqual(position, {"x": 0, "y": 0})
        self.assertEqual(self.error_text, "")
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)
        self.assertEqual(self.tk.Scrollbar.call_count, 2)

    def test_imports_do_not_initialize_tkinter_or_generate_a_maze(self) -> None:
        try:
            with (
                patch.dict(sys.modules, {"tkinter": None}),
                patch("maze.generation.generate_maze") as generate,
                patch("maze.gui.renderer.draw_maze") as draw,
            ):
                importlib.reload(window)
                importlib.reload(app)
                generate.assert_not_called()
                draw.assert_not_called()
        finally:
            importlib.reload(window)
            importlib.reload(app)
        self.tk.Tk.assert_not_called()


if __name__ == "__main__":
    unittest.main()
