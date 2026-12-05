"""Headless tests for maze generation controls and window behavior."""

import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, call, patch

import maze.app as app
import maze.gui.window as window
from maze.generation import generate_maze
from maze.gui.renderer import PATH_TAG, draw_maze, draw_solution_path
from maze.maze import Maze
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics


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


class FakeCombobox(FakeWidget):
    def __init__(self, parent: object, *, values: tuple[str, ...], state: str) -> None:
        super().__init__(parent)
        self.values = values
        self.state = state
        self.value = ""

    def set(self, value: str) -> None:
        self.value = value

    def get(self) -> str:
        return self.value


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
        self.empty_labels: list[FakeLabel] = []
        self.comboboxes: list[FakeCombobox] = []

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
        self.ttk = ModuleType("tkinter.ttk")
        self.ttk.Combobox = Mock(side_effect=self._make_combobox)
        self.tk.ttk = self.ttk
        tkinter_patch = patch.dict(
            sys.modules, {"tkinter": self.tk, "tkinter.ttk": self.ttk}
        )
        tkinter_patch.start()
        self.addCleanup(tkinter_patch.stop)
        path_patch = patch.object(window, "draw_solution_path")
        self.path_overlay = path_patch.start()
        self.addCleanup(path_patch.stop)

    def _make_label(self, parent: object, **options: object) -> FakeLabel:
        label = FakeLabel(parent, text=options["text"])
        self.labels.append(label)
        if label.text == "":
            self.empty_labels.append(label)
        return label

    def _make_entry(self, parent: object, **options: object) -> FakeEntry:
        entry = FakeEntry(parent)
        self.entries[self.labels[-1].text.removesuffix(":")] = entry
        return entry

    def _make_button(self, parent: object, **options: object) -> FakeButton:
        button = FakeButton(parent, text=options["text"], command=options["command"])
        self.buttons.append(button)
        return button

    def _make_combobox(self, parent: object, **options: object) -> FakeCombobox:
        combobox = FakeCombobox(
            parent, values=options["values"], state=options["state"]
        )
        self.comboboxes.append(combobox)
        return combobox

    @property
    def button(self) -> FakeButton:
        return next(button for button in self.buttons if button.text == "Generate New Maze")

    @property
    def run_button(self) -> FakeButton:
        return next(button for button in self.buttons if button.text == "Run Search")

    @property
    def algorithm_box(self) -> FakeCombobox:
        return self.comboboxes[0]

    @property
    def error_text(self) -> str:
        return self.empty_labels[0].text

    @property
    def result_text(self) -> str:
        return self.empty_labels[1].text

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
            [label.text for label in self.labels[:6]],
            [f"{name}:" for name in DEFAULT_VALUES],
        )
        self.assertEqual(self.error_text, "")
        self.assertEqual(self.result_text, "")
        self.assertEqual(len(self.buttons), 2)
        self.assertEqual(self.button.text, "Generate New Maze")
        self.assertIs(self.button.parent, self.controls)
        self.assertEqual(self.run_button.text, "Run Search")
        self.ttk.Combobox.assert_called_once_with(
            self.controls,
            values=("BFS", "DFS", "UCS", "Greedy Best-First", "A*"),
            state="readonly",
            width=18,
        )
        self.assertEqual(self.algorithm_box.get(), "BFS")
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

    def test_selection_waits_for_run_and_rejects_injected_unknown_name(self) -> None:
        maze = Maze(1, 1)
        result = SearchResult(
            found=True,
            path=(maze.start,),
            statistics=SearchStatistics(1, 0, 0, 0),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.0)
            ) as measure,
        ):
            window.launch_window()
            self.algorithm_box.set("A*")
            self.assertEqual(self.result_text, "")
            measure.assert_not_called()
            self.path_overlay.assert_not_called()

            before_canvas = list(self.canvas.mock_calls)
            self.algorithm_box.set("Unknown")
            self.run_button.invoke()
            measure.assert_not_called()
            self.path_overlay.assert_not_called()
            self.assertEqual(self.error_text, "Select a valid algorithm.")
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.canvas.mock_calls, before_canvas)

            self.algorithm_box.set("BFS")
            self.run_button.invoke()
            self.assertEqual(self.error_text, "")
            self.assertIn("Algorithm: BFS", self.result_text)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.algorithm_box.set("A*")
            self.assertIn("Algorithm: BFS", self.result_text)
            self.path_overlay.assert_called_once_with(
                self.canvas, maze, result.path, cell_size=32
            )

        generate.assert_called_once()
        draw.assert_called_once()
        measure.assert_called_once()

    def test_each_algorithm_is_instantiated_and_receives_the_current_maze(self) -> None:
        maze = Maze(1, 3)
        result = SearchResult(
            found=True,
            path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(95, 72, 2, 64),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.000431)
            ) as measure,
        ):
            window.launch_window()
            before_canvas = list(self.canvas.mock_calls)
            for name, algorithm_type in window.ALGORITHMS.items():
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    algorithm, received_maze = measure.call_args.args
                    self.assertIsInstance(algorithm, algorithm_type)
                    self.assertIs(received_maze, maze)
                    self.assertEqual(
                        self.path_overlay.call_args,
                        call(self.canvas, maze, result.path, cell_size=32),
                    )
                    self.assertEqual(
                        self.result_text,
                        "\n".join((
                            f"Algorithm: {name}",
                            "Status: Path found",
                            "Path length: 2 moves",
                            "Path cost: 64",
                            "Nodes discovered: 95",
                            "Nodes expanded: 72",
                            "Execution time: 0.000431 s",
                        )),
                    )
                    self.assertEqual(self.canvas.mock_calls, before_canvas)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 5)
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)
        self.root.mainloop.assert_called_once_with()

    def test_real_algorithms_share_one_weighted_maze_without_redrawing(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        before_json = maze.to_json()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution",
                wraps=window.measure_search_execution,
            ) as measure,
        ):
            window.launch_window()
            before_canvas = list(self.canvas.mock_calls)
            for name in window.ALGORITHMS:
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    self.assertIs(measure.call_args.args[1], maze)
                    overlay_canvas, overlay_maze, overlay_path = (
                        self.path_overlay.call_args.args
                    )
                    self.assertIs(overlay_canvas, self.canvas)
                    self.assertIs(overlay_maze, maze)
                    self.assertEqual(overlay_path[0], maze.start)
                    self.assertEqual(overlay_path[-1], maze.goal)
                    self.assertTrue(self.result_text.startswith(f"Algorithm: {name}\n"))
                    self.assertIn("Status: Path found", self.result_text)
                    self.assertRegex(self.result_text, r"Execution time: \d+\.\d{6} s")
                    self.assertEqual(self.canvas.mock_calls, before_canvas)
                    self.assertEqual(maze.to_json(), before_json)
                    if name in ("BFS", "Greedy Best-First"):
                        self.assertIn("Path length: 2 moves", self.result_text)
                        self.assertIn("Path cost: 10", self.result_text)
                    if name in ("UCS", "A*"):
                        self.assertIn("Path cost: 4", self.result_text)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 5)
        self.assertEqual(self.result_text.splitlines()[0], "Algorithm: A*")

    def test_result_formatting_covers_failure_zero_moves_and_missing_statistics(self) -> None:
        failed = SearchResult(found=False, statistics=SearchStatistics(5, 4))
        self.assertEqual(
            window._format_search_result("BFS", failed, 0.2),
            "\n".join((
                "Algorithm: BFS",
                "Status: No path found",
                "Path length: N/A",
                "Path cost: N/A",
                "Nodes discovered: 5",
                "Nodes expanded: 4",
                "Execution time: 0.200000 s",
            )),
        )
        zero = SearchResult(
            found=True,
            path=((0, 0),),
            statistics=SearchStatistics(1, 0, 0, 0),
        )
        self.assertIn("Status: Path found", window._format_search_result("A*", zero, 0))
        self.assertIn("Path length: 0 moves", window._format_search_result("A*", zero, 0))
        self.assertIn("Path cost: 0", window._format_search_result("A*", zero, 0))
        missing = SearchResult(found=False)
        self.assertIn(
            "Nodes discovered: N/A",
            window._format_search_result("DFS", missing, 0),
        )

    def test_unreachable_and_shared_endpoints_display_actual_search_results(self) -> None:
        unreachable = Maze(3, 3)
        unreachable.set_wall((0, 1))
        unreachable.set_wall((1, 0))
        shared = Maze(1, 1)
        with (
            patch.object(window, "generate_maze", side_effect=(unreachable, shared)),
            patch.object(window, "draw_maze"),
        ):
            window.launch_window()
            self.run_button.invoke()
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertIn("Path cost: N/A", self.result_text)
            self.assertIn("Nodes discovered: 1", self.result_text)
            self.assertIn("Nodes expanded: 1", self.result_text)
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, unreachable, (), cell_size=32),
            )

            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "1"
            self.button.invoke()
            self.assertEqual(self.result_text, "")
            self.run_button.invoke()
            self.assertIn("Status: Path found", self.result_text)
            self.assertIn("Path length: 0 moves", self.result_text)
            self.assertIn("Path cost: 0", self.result_text)
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, shared, ((0, 0),), cell_size=32),
            )

    def test_regeneration_updates_search_maze_only_after_success(self) -> None:
        first = Maze(2, 3)
        second = Maze(1, 1)
        first_json = first.to_json()
        second_json = second.to_json()
        with (
            patch.object(window, "generate_maze", side_effect=(first, second)) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution",
                wraps=window.measure_search_execution,
            ) as measure,
        ):
            self.path_overlay.side_effect = draw_solution_path
            window.launch_window()
            self.run_button.invoke()
            first_result = self.result_text
            self.assertIn("Algorithm: BFS", first_result)
            self.assertIs(measure.call_args.args[1], first)

            before_canvas = list(self.canvas.mock_calls)
            self.algorithm_box.set("A*")
            self.entries["Rows"].value = "51"
            self.entries["Columns"].value = "50"
            self.button.invoke()
            self.assertEqual(self.result_text, first_result)
            self.assertEqual(self.algorithm_box.get(), "A*")
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(self.path_overlay.call_count, 1)
            self.run_button.invoke()
            self.assertIs(measure.call_args.args[1], first)

            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "1"
            self.button.invoke()
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.algorithm_box.get(), "A*")
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 2)
            self.run_button.invoke()
            self.assertIs(measure.call_args.args[1], second)
            self.assertIn("Algorithm: A*", self.result_text)
            self.assertIn("Path length: 0 moves", self.result_text)
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, second, ((0, 0),), cell_size=32),
            )

        self.assertEqual(draw.call_count, 2)
        self.assertEqual(first.to_json(), first_json)
        self.assertEqual(second.to_json(), second_json)
        self.tk.Tk.assert_called_once_with()
        self.tk.Canvas.assert_called_once_with(self.canvas_frame)

    def test_multiple_searches_replace_paths_without_redrawing_or_scrolling(self) -> None:
        maze = Maze(2, 3)
        maze.set_endpoints((0, 0), (0, 2))
        maze.set_cost((0, 1), 9)
        before = maze.to_json()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
        ):
            self.path_overlay.side_effect = draw_solution_path
            window.launch_window()
            self.canvas.reset_mock()
            for count, name in enumerate(("BFS", "UCS", "A*"), start=1):
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    self.assertEqual(self.path_overlay.call_count, count)
                    overlay_canvas, overlay_maze, path = self.path_overlay.call_args.args
                    self.assertIs(overlay_canvas, self.canvas)
                    self.assertIs(overlay_maze, maze)
                    self.assertEqual(path[0], maze.start)
                    self.assertEqual(path[-1], maze.goal)
                    self.assertTrue(self.result_text.startswith(f"Algorithm: {name}\n"))
                    self.assertEqual(maze.to_json(), before)

            self.algorithm_box.set("DFS")
            self.assertTrue(self.result_text.startswith("Algorithm: A*\n"))
            self.assertEqual(self.path_overlay.call_count, 3)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(self.canvas.delete.call_args_list, [call(PATH_TAG)] * 3)
        self.assertFalse(self.canvas.configure.called)
        self.assertFalse(self.canvas.xview_moveto.called)
        self.assertFalse(self.canvas.yview_moveto.called)
        self.assertEqual(self.tk.Canvas.call_count, 1)
        self.assertEqual(self.root.mainloop.call_count, 1)
        self.assertIn("Path cost: 4", self.result_text)

    def test_unsuccessful_search_clears_previous_path_overlay(self) -> None:
        maze = Maze(1, 1)
        before = maze.to_json()
        success = SearchResult(
            found=True, path=((0, 0),), statistics=SearchStatistics(1, 0, 0, 0)
        )
        failure = SearchResult(found=False, statistics=SearchStatistics(1, 1))
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution",
                side_effect=((success, 0.1), (failure, 0.2)),
            ) as measure,
        ):
            self.path_overlay.side_effect = draw_solution_path
            window.launch_window()
            self.canvas.reset_mock()
            self.run_button.invoke()
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, success.path, cell_size=32),
            )
            self.assertEqual(self.canvas.create_rectangle.call_count, 1)

            self.run_button.invoke()
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, (), cell_size=32),
            )
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertEqual(self.canvas.create_rectangle.call_count, 1)
            self.assertEqual(
                self.canvas.delete.call_args_list,
                [call(PATH_TAG), call(PATH_TAG)],
            )
            self.assertEqual(maze.to_json(), before)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 2)

    def test_imports_do_not_initialize_tkinter_or_generate_a_maze(self) -> None:
        try:
            with (
                patch.dict(sys.modules, {"tkinter": None, "tkinter.ttk": None}),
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
