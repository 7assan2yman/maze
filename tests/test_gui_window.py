"""Headless tests for maze generation controls and window behavior."""

import importlib
import sys
import unittest
from collections.abc import Callable
from types import ModuleType
from unittest.mock import Mock, call, patch

import maze.app as app
import maze.gui.window as window
from maze.generation import generate_maze
from maze.gui.renderer import (
    DISCOVERED_COLOR, GRID_COLOR, PATH_COLOR, PATH_TAG, SEARCH_TAG, WALL_COLOR,
    WEIGHTED_COLOR, draw_maze, draw_search_event, draw_solution_path,
)
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.timing import measure_search_execution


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
    def __init__(
        self, parent: object, *, text: str, command: object, state: str = "normal"
    ) -> None:
        super().__init__(parent)
        self.text = text
        self.command = command
        self.state = state

    def configure(
        self, *, text: str | None = None, state: str | None = None
    ) -> None:
        if text is not None:
            self.text = text
        if state is not None:
            self.state = state

    def invoke(self) -> None:
        if self.state != "disabled":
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


class FakeScheduler:
    """Run Tkinter after callbacks only when a test advances the clock."""

    def __init__(self) -> None:
        self.pending: dict[str, Callable[[], None]] = {}
        self.scheduled: list[tuple[str, int, Callable[[], None]]] = []
        self.cancelled: list[str] = []

    def after(self, delay: int, callback: Callable[[], None]) -> str:
        identifier = f"after-{len(self.scheduled) + 1}"
        self.scheduled.append((identifier, delay, callback))
        self.pending[identifier] = callback
        return identifier

    def cancel(self, identifier: str) -> None:
        self.cancelled.append(identifier)
        self.pending.pop(identifier, None)

    def advance(self) -> None:
        identifier = next(iter(self.pending))
        self.pending.pop(identifier)()


class TestLaunchWindow(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Mock()
        self.scheduler = FakeScheduler()
        self.root.after.side_effect = self.scheduler.after
        self.root.after_cancel.side_effect = self.scheduler.cancel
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
        event_patch = patch.object(window, "draw_search_event")
        self.event_overlay = event_patch.start()
        self.addCleanup(event_patch.stop)

    def finish_animation(self) -> None:
        for _ in range(10000):
            if not self.scheduler.pending:
                return
            self.scheduler.advance()
        self.fail("animation did not finish")

    @staticmethod
    def record_real_searches():
        records = []

        def execute(algorithm, maze):
            result, elapsed = measure_search_execution(algorithm, maze)
            records.append((algorithm, maze, result, elapsed))
            return result, elapsed

        return records, execute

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
        button = FakeButton(
            parent, text=options["text"], command=options["command"],
            state=options.get("state", "normal"),
        )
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
    def pause_button(self) -> FakeButton:
        return self.buttons[2]

    @property
    def step_button(self) -> FakeButton:
        return self.buttons[3]

    @property
    def algorithm_box(self) -> FakeCombobox:
        return self.comboboxes[0]

    @property
    def speed_box(self) -> FakeCombobox:
        return self.comboboxes[1]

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
        self.assertEqual(len(self.buttons), 4)
        self.assertNotIn("Replay", [button.text for button in self.buttons])
        self.assertEqual(self.button.text, "Generate New Maze")
        self.assertIs(self.button.parent, self.controls)
        self.assertEqual(self.run_button.text, "Run Search")
        self.assertEqual(self.pause_button.text, "Pause")
        self.assertEqual(self.pause_button.state, "disabled")
        self.assertEqual((self.step_button.text, self.step_button.state),
                         ("Step Forward", "disabled"))
        self.assertEqual(self.ttk.Combobox.call_count, 2)
        self.assertEqual(
            self.ttk.Combobox.call_args_list,
            [
                call(
                    self.controls,
                    values=("BFS", "DFS", "UCS", "Greedy Best-First", "A*"),
                    state="readonly",
                    width=18,
                ),
                call(
                    self.controls, values=("Slow", "Normal", "Fast"),
                    state="readonly", width=18,
                ),
            ],
        )
        self.assertEqual(self.algorithm_box.get(), "BFS")
        self.assertEqual(self.speed_box.get(), "Normal")
        self.assertEqual(self.speed_box.state, "readonly")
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
        self.root.protocol.assert_called_once()
        self.assertFalse(self.scheduler.pending)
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
            self.assertIn("Algorithm: BFS\nStatus: Path found", self.result_text)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(self.step_button.state, "disabled")
            self.algorithm_box.set("A*")
            self.assertIn("Algorithm: BFS", self.result_text)
            self.assertEqual(
                self.path_overlay.call_args_list,
                [
                    call(self.canvas, maze, (), cell_size=32),
                    call(self.canvas, maze, result.path, cell_size=32),
                ],
            )
            previous_result = self.result_text
            previous_canvas = list(self.canvas.mock_calls)
            self.algorithm_box.set("Unknown")
            self.run_button.invoke()
            self.assertEqual(self.error_text, "Select a valid algorithm.")
            self.assertEqual(self.result_text, previous_result)
            self.assertEqual(self.canvas.mock_calls, previous_canvas)
            self.assertEqual(self.path_overlay.call_count, 2)
            self.assertFalse(self.scheduler.pending)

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
            before_configure = self.canvas.configure.call_count
            before_scroll = self.canvas.xview_moveto.call_count
            for name, algorithm_type in window.ALGORITHMS.items():
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    algorithm, received_maze = measure.call_args.args
                    self.assertIsInstance(algorithm, algorithm_type)
                    self.assertIs(received_maze, maze)
                    self.assertFalse(self.scheduler.pending)
                    self.finish_animation()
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
                    self.assertEqual(self.canvas.configure.call_count, before_configure)
                    self.assertEqual(self.canvas.xview_moveto.call_count, before_scroll)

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
            before_configure = self.canvas.configure.call_count
            before_scroll = self.canvas.xview_moveto.call_count
            for name in window.ALGORITHMS:
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    self.assertIs(measure.call_args.args[1], maze)
                    self.finish_animation()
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
                    self.assertEqual(self.canvas.configure.call_count, before_configure)
                    self.assertEqual(self.canvas.xview_moveto.call_count, before_scroll)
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
            self.finish_animation()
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
            self.finish_animation()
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
            self.finish_animation()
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
            self.assertEqual(self.path_overlay.call_count, 2)
            self.run_button.invoke()
            self.assertIs(measure.call_args.args[1], first)
            self.finish_animation()

            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "1"
            self.button.invoke()
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.algorithm_box.get(), "A*")
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 2)
            self.run_button.invoke()
            self.assertIs(measure.call_args.args[1], second)
            self.finish_animation()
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
                    self.assertEqual(
                        self.result_text,
                        f"Algorithm: {name}\nStatus: Animating exploration...",
                    )
                    self.finish_animation()
                    self.assertEqual(self.path_overlay.call_count, count * 2)
                    overlay_canvas, overlay_maze, path = self.path_overlay.call_args.args
                    self.assertIs(overlay_canvas, self.canvas)
                    self.assertIs(overlay_maze, maze)
                    self.assertEqual(path[0], maze.start)
                    self.assertEqual(path[-1], maze.goal)
                    self.assertTrue(self.result_text.startswith(f"Algorithm: {name}\n"))
                    self.assertEqual(maze.to_json(), before)

            self.algorithm_box.set("DFS")
            self.assertTrue(self.result_text.startswith("Algorithm: A*\n"))
            self.assertEqual(self.path_overlay.call_count, 6)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(
            self.canvas.delete.call_args_list,
            [call(SEARCH_TAG), call(PATH_TAG), call(SEARCH_TAG), call(PATH_TAG)] * 3,
        )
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
            self.finish_animation()
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, success.path, cell_size=32),
            )
            self.assertEqual(self.canvas.create_rectangle.call_count, 1)

            self.run_button.invoke()
            self.finish_animation()
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, (), cell_size=32),
            )
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertEqual(self.canvas.create_rectangle.call_count, 1)
            self.assertEqual(
                self.canvas.delete.call_args_list,
                [
                    call(SEARCH_TAG), call(PATH_TAG), call(SEARCH_TAG), call(PATH_TAG),
                    call(SEARCH_TAG), call(PATH_TAG), call(SEARCH_TAG),
                ],
            )
            self.assertEqual(maze.to_json(), before)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 2)

    def test_playback_renders_one_recorded_event_per_callback_in_order(self) -> None:
        maze = Maze(1, 3)
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.EXPANDED, (0, 1)),
            SearchEvent(SearchEventType.DISCOVERED, (0, 2)),
            SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),
        )
        result = SearchResult(
            found=True,
            path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(3, 2, 2, 2),
            events=events,
        )
        before = maze.to_json()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.000431)
            ) as measure,
        ):
            window.launch_window()
            before_configure = self.canvas.configure.call_count
            before_x = self.canvas.xview_moveto.call_count
            before_y = self.canvas.yview_moveto.call_count
            self.run_button.invoke()

            self.assertEqual(
                self.result_text,
                "Algorithm: BFS\nStatus: Animating exploration...",
            )
            measure.assert_called_once()
            self.assertIs(measure.call_args.args[1], maze)
            self.event_overlay.assert_not_called()
            self.path_overlay.assert_called_once_with(
                self.canvas, maze, (), cell_size=window.CELL_SIZE
            )
            self.assertEqual(len(self.scheduler.pending), 1)

            for index, event in enumerate(events, start=1):
                self.scheduler.advance()
                self.assertEqual(self.event_overlay.call_count, index)
                self.assertEqual(
                    self.event_overlay.call_args,
                    call(self.canvas, maze, event, cell_size=window.CELL_SIZE),
                )
                if index < len(events):
                    self.assertEqual(self.path_overlay.call_count, 1)
                    self.assertEqual(
                        self.result_text,
                        "Algorithm: BFS\nStatus: Animating exploration...",
                    )
                    self.assertEqual(len(self.scheduler.pending), 1)
                else:
                    self.assertEqual(self.path_overlay.call_count, 2)
                    self.assertFalse(self.scheduler.pending)

            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=window.CELL_SIZE)
                 for event in events],
            )
            self.assertEqual(
                self.path_overlay.call_args_list[-1],
                call(self.canvas, maze, result.path, cell_size=window.CELL_SIZE),
            )
            self.assertEqual(
                self.result_text,
                "\n".join((
                    "Algorithm: BFS", "Status: Path found", "Path length: 2 moves",
                    "Path cost: 2", "Nodes discovered: 3", "Nodes expanded: 2",
                    "Execution time: 0.000431 s",
                )),
            )
            self.assertEqual(self.canvas.delete.call_args_list, [call(SEARCH_TAG)] * 2)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            self.assertEqual(len(self.scheduler.scheduled), len(events))
            self.assertTrue(all(
                delay == window.ANIMATION_DELAY_MS
                for _, delay, _ in self.scheduler.scheduled
            ))
            self.assertEqual(self.canvas.configure.call_count, before_configure)
            self.assertEqual(self.canvas.xview_moveto.call_count, before_x)
            self.assertEqual(self.canvas.yview_moveto.call_count, before_y)
            self.assertEqual(maze.to_json(), before)
            self.scheduler.scheduled[-1][2]()
            self.assertEqual(self.path_overlay.call_count, 2)

        generate.assert_called_once()
        draw.assert_called_once()

    def test_failed_and_empty_event_playback_finish_without_stale_path(self) -> None:
        maze = Maze(1, 1)
        success = SearchResult(
            found=True, path=(maze.start,), statistics=SearchStatistics(1, 0, 0, 0),
            events=(),
        )
        failed_events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.EXPANDED, maze.start),
        )
        failure = SearchResult(
            found=False, statistics=SearchStatistics(1, 1), events=failed_events,
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(
                window, "measure_search_execution",
                side_effect=((success, 0.1), (failure, 0.2)),
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.assertFalse(self.scheduler.pending)
            self.event_overlay.assert_not_called()
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, (maze.start,), cell_size=window.CELL_SIZE),
            )
            self.assertIn("Path length: 0 moves", self.result_text)
            self.assertIn("Execution time: 0.100000 s", self.result_text)

            self.run_button.invoke()
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, (), cell_size=window.CELL_SIZE),
            )
            self.assertIn("Animating exploration", self.result_text)
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=window.CELL_SIZE)
                 for event in failed_events],
            )
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertIn("Execution time: 0.200000 s", self.result_text)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.path_overlay.call_count, 3)
            self.assertEqual(self.canvas.delete.call_args_list, [call(SEARCH_TAG)] * 4)

        self.assertEqual(measure.call_count, 2)

    def test_new_search_cancels_old_playback_and_ignores_stale_callback(self) -> None:
        maze = Maze(1, 3)
        bfs_events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
        )
        astar_events = (SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),)
        path = ((0, 0), (0, 1), (0, 2))
        bfs_result = SearchResult(
            found=True, path=path, statistics=SearchStatistics(3, 2, 2, 2),
            events=bfs_events,
        )
        astar_result = SearchResult(
            found=True, path=path, statistics=SearchStatistics(3, 1, 2, 2),
            events=astar_events,
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution",
                side_effect=((bfs_result, 0.1), (astar_result, 0.2)),
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.scheduler.advance()
            self.assertEqual(self.event_overlay.call_count, 1)
            old_id, _, old_callback = self.scheduler.scheduled[-1]

            self.algorithm_box.set("A*")
            self.run_button.invoke()
            self.assertIn(old_id, self.scheduler.cancelled)
            self.assertNotIn(old_id, self.scheduler.pending)
            self.assertEqual(self.event_overlay.call_count, 1)
            self.assertEqual(
                self.result_text,
                "Algorithm: A*\nStatus: Animating exploration...",
            )
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "normal"))
            pending = dict(self.scheduler.pending)
            old_callback()
            self.assertEqual(self.scheduler.pending, pending)
            self.assertEqual(self.event_overlay.call_count, 1)
            self.assertEqual(len(self.scheduler.pending), 1)

            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [
                    call(self.canvas, maze, bfs_events[0], cell_size=window.CELL_SIZE),
                    call(self.canvas, maze, astar_events[0], cell_size=window.CELL_SIZE),
                ],
            )
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, astar_result.path, cell_size=window.CELL_SIZE),
            )
            self.assertIn("Algorithm: A*", self.result_text)
            self.assertIn("Execution time: 0.200000 s", self.result_text)
            self.assertFalse(self.scheduler.pending)

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 2)

    def test_invalid_selection_does_not_cancel_playback(self) -> None:
        maze = Maze(1, 1)
        result = SearchResult(
            found=True, path=(maze.start,), statistics=SearchStatistics(1, 0, 0, 0),
            events=(SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.1)
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            pending = dict(self.scheduler.pending)
            self.algorithm_box.set("Unknown")
            self.run_button.invoke()
            self.assertEqual(self.error_text, "Select a valid algorithm.")
            self.assertEqual(self.scheduler.pending, pending)
            self.assertEqual(self.scheduler.cancelled, [])
            self.assertEqual(self.path_overlay.call_count, 1)
            self.finish_animation()
            self.assertIn("Algorithm: BFS", self.result_text)
            self.assertIn("Status: Path found", self.result_text)
            measure.assert_called_once()

    def test_regeneration_cancels_only_after_successful_generation(self) -> None:
        first, second = Maze(1, 3), Maze(1, 1)
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),
        )
        first_result = SearchResult(
            found=True, path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(3, 2, 2, 2), events=events,
        )
        second_result = SearchResult(
            found=True, path=(second.start,), statistics=SearchStatistics(1, 0, 0, 0),
            events=(SearchEvent(SearchEventType.GOAL_FOUND, second.goal),),
        )
        with (
            patch.object(window, "generate_maze", side_effect=(first, second)) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution",
                side_effect=((first_result, 0.1), (second_result, 0.2)),
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.scheduler.advance()
            self.canvas.xview_moveto(0.4)
            self.canvas.yview_moveto(0.6)
            self.entries["Rows"].value = "51"
            self.entries["Columns"].value = "50"
            before_canvas = list(self.canvas.mock_calls)
            before_pending = dict(self.scheduler.pending)
            self.button.invoke()
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(self.scheduler.pending, before_pending)
            self.assertEqual(self.scheduler.cancelled, [])
            self.assertIn("Animating exploration", self.result_text)
            self.assertEqual(self.error_text, "Maze is too large. Maximum: 2500 cells.")
            self.scheduler.advance()
            self.assertEqual(self.event_overlay.call_count, 2)

            old_id, _, old_callback = self.scheduler.scheduled[-1]
            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "1"
            self.button.invoke()
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 2)
            self.assertIn(old_id, self.scheduler.cancelled)
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 2)
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.algorithm_box.get(), "BFS")
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            self.assertEqual(self.error_text, "")
            old_callback()
            self.assertEqual(self.event_overlay.call_count, 2)
            self.assertFalse(self.scheduler.pending)

            self.run_button.invoke()
            self.finish_animation()
            self.assertIs(measure.call_args.args[1], second)
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, second, (second.start,), cell_size=window.CELL_SIZE),
            )
            self.assertIn("Path length: 0 moves", self.result_text)

        self.assertEqual(measure.call_count, 2)

    def test_closing_window_cancels_pending_callback(self) -> None:
        maze = Maze(1, 1)
        result = SearchResult(
            found=True, path=(maze.start,), statistics=SearchStatistics(1, 0, 0, 0),
            events=(SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.1)
            ),
        ):
            window.launch_window()
            self.run_button.invoke()
            identifier, _, callback = self.scheduler.scheduled[-1]
            self.root.protocol.assert_called_once()
            self.assertEqual(self.root.protocol.call_args.args[0], "WM_DELETE_WINDOW")
            self.root.protocol.call_args.args[1]()

            self.assertIn(identifier, self.scheduler.cancelled)
            self.assertFalse(self.scheduler.pending)
            self.root.destroy.assert_called_once_with()
            before_canvas = list(self.canvas.mock_calls)
            callback()
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.event_overlay.assert_not_called()
            self.assertEqual(self.path_overlay.call_count, 1)

    def test_speed_selected_before_search_and_after_completion(self) -> None:
        maze = Maze(1, 2)
        result = SearchResult(
            found=True,
            path=(maze.start, maze.goal),
            statistics=SearchStatistics(2, 1, 1, 1),
            events=(SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.25)
            ) as measure,
        ):
            window.launch_window()
            self.assertEqual(window.ANIMATION_SPEEDS,
                             {"Slow": 150, "Normal": 20, "Fast": 5})
            self.speed_box.set("Slow")
            self.pause_button.invoke()
            self.assertFalse(self.scheduler.pending)
            measure.assert_not_called()

            self.run_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)
            self.finish_animation()
            self.assertEqual(self.result_text.splitlines()[-1],
                             "Execution time: 0.250000 s")
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            scheduled_count = len(self.scheduler.scheduled)
            self.speed_box.set("Fast")
            self.assertEqual(len(self.scheduler.scheduled), scheduled_count)
            self.assertFalse(self.scheduler.pending)

            self.run_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.finish_animation()
            self.assertEqual(self.speed_box.get(), "Fast")
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(measure.call_count, 2)

        generate.assert_called_once()
        draw.assert_called_once()

    def test_speed_changes_apply_after_already_scheduled_frame(self) -> None:
        maze = Maze(1, 3)
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),
        )
        result = SearchResult(
            found=True,
            path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(3, 2, 2, 2),
            events=events,
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.1)
            ) as measure,
        ):
            window.launch_window()
            self.speed_box.set("Slow")
            self.run_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)
            self.scheduler.advance()
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)

            self.speed_box.set("Fast")
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)
            self.assertEqual(self.event_overlay.call_count, 1)
            self.scheduler.advance()
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)

            self.speed_box.set("Slow")
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.scheduler.advance()
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=window.CELL_SIZE)
                 for event in events],
            )
            self.assertIn("Execution time: 0.100000 s", self.result_text)
            self.assertEqual(self.pause_button.state, "disabled")
            measure.assert_called_once()

        generate.assert_called_once()
        draw.assert_called_once()

    def test_pause_resume_preserves_progress_overlays_and_results(self) -> None:
        maze = Maze(1, 3)
        maze.set_cost((0, 1), 9)
        before_maze = maze.to_json()
        events = (
            SearchEvent(SearchEventType.DISCOVERED, (0, 0)),
            SearchEvent(SearchEventType.EXPANDED, (0, 0)),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.GOAL_FOUND, (0, 2)),
        )
        result = SearchResult(
            found=True,
            path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(3, 2, 2, 10),
            events=events,
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.12)
            ) as measure,
        ):
            self.event_overlay.side_effect = draw_search_event
            window.launch_window()
            self.run_button.invoke()
            self.scheduler.advance()
            self.scheduler.advance()
            self.assertEqual(self.event_overlay.call_count, 2)
            pending_id, _, stale_callback = self.scheduler.scheduled[-1]
            before_canvas = list(self.canvas.mock_calls)

            self.pause_button.invoke()
            self.assertIn(pending_id, self.scheduler.cancelled)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Resume", "normal"))
            self.assertEqual(
                self.result_text,
                "Algorithm: BFS\nStatus: Paused\nProgress: 2 / 4 events",
            )
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(self.event_overlay.call_count, 2)
            self.assertEqual(self.path_overlay.call_count, 1)
            stale_callback()
            self.assertEqual(self.event_overlay.call_count, 2)
            self.assertEqual(self.canvas.mock_calls, before_canvas)

            self.speed_box.set("Fast")
            self.pause_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "normal"))
            self.assertEqual(
                self.result_text,
                "Algorithm: BFS\nStatus: Animating exploration...",
            )
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.scheduler.advance()
            self.assertEqual(
                self.event_overlay.call_args,
                call(self.canvas, maze, events[2], cell_size=window.CELL_SIZE),
            )
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=window.CELL_SIZE)
                 for event in events],
            )
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, result.path, cell_size=window.CELL_SIZE),
            )
            self.assertIn("Path cost: 10", self.result_text)
            self.assertIn("Execution time: 0.120000 s", self.result_text)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(maze.to_json(), before_maze)
            measure.assert_called_once()

        generate.assert_called_once()
        draw.assert_called_once()

    def test_rapid_pause_resume_never_leaves_duplicate_callbacks(self) -> None:
        maze = Maze(1, 1)
        event = SearchEvent(SearchEventType.GOAL_FOUND, maze.goal)
        result = SearchResult(
            found=True, path=(maze.start,),
            statistics=SearchStatistics(1, 0, 0, 0), events=(event,),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.1)
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            stale_callbacks = []
            for _ in range(2):
                identifier, _, callback = self.scheduler.scheduled[-1]
                stale_callbacks.append(callback)
                self.pause_button.invoke()
                self.assertIn(identifier, self.scheduler.cancelled)
                self.assertFalse(self.scheduler.pending)
                self.pause_button.invoke()
                self.assertEqual(len(self.scheduler.pending), 1)
            for callback in stale_callbacks:
                callback()
            self.assertEqual(len(self.scheduler.pending), 1)
            self.event_overlay.assert_not_called()
            self.finish_animation()
            self.event_overlay.assert_called_once_with(
                self.canvas, maze, event, cell_size=window.CELL_SIZE
            )
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(self.pause_button.state, "disabled")
            measure.assert_called_once()

    def test_new_search_while_paused_starts_at_zero_with_current_speed(self) -> None:
        maze = Maze(1, 2)
        old_events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
        )
        new_event = SearchEvent(SearchEventType.GOAL_FOUND, maze.goal)
        path = (maze.start, maze.goal)
        old_result = SearchResult(
            found=True, path=path, statistics=SearchStatistics(2, 1, 1, 1),
            events=old_events,
        )
        new_result = SearchResult(
            found=True, path=path, statistics=SearchStatistics(2, 0, 1, 1),
            events=(new_event,),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution",
                side_effect=((old_result, 0.1), (new_result, 0.2)),
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.scheduler.advance()
            _, _, old_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.assertIn("Progress: 1 / 2 events", self.result_text)
            self.speed_box.set("Fast")
            paused_text = self.result_text
            self.algorithm_box.set("Unknown")
            self.run_button.invoke()
            self.assertEqual(self.result_text, paused_text)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Resume", "normal"))
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(measure.call_count, 1)
            self.algorithm_box.set("A*")
            self.run_button.invoke()
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "normal"))
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.assertEqual(
                self.result_text,
                "Algorithm: A*\nStatus: Animating exploration...",
            )
            old_callback()
            self.assertEqual(self.event_overlay.call_count, 1)
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [
                    call(self.canvas, maze, old_events[0], cell_size=window.CELL_SIZE),
                    call(self.canvas, maze, new_event, cell_size=window.CELL_SIZE),
                ],
            )
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, new_result.path, cell_size=window.CELL_SIZE),
            )
            self.assertIn("Algorithm: A*", self.result_text)
            self.assertIn("Execution time: 0.200000 s", self.result_text)
            self.assertEqual(self.pause_button.state, "disabled")

        generate.assert_called_once()
        draw.assert_called_once()
        self.assertEqual(measure.call_count, 2)

    def test_regeneration_while_paused_preserves_or_resets_playback(self) -> None:
        first, second = Maze(1, 2), Maze(1, 1)
        first_events = (
            SearchEvent(SearchEventType.DISCOVERED, first.start),
            SearchEvent(SearchEventType.GOAL_FOUND, first.goal),
        )
        first_result = SearchResult(
            found=True, path=(first.start, first.goal),
            statistics=SearchStatistics(2, 1, 1, 1), events=first_events,
        )
        second_result = SearchResult(
            found=True, path=(second.start,),
            statistics=SearchStatistics(1, 0, 0, 0), events=(),
        )
        with (
            patch.object(window, "generate_maze", side_effect=(first, second)) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(
                window, "measure_search_execution",
                side_effect=((first_result, 0.1), (second_result, 0.2)),
            ) as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.scheduler.advance()
            _, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            paused_text = self.result_text
            self.speed_box.set("Fast")
            self.algorithm_box.set("A*")
            self.entries["Rows"].value = "51"
            self.entries["Columns"].value = "50"
            before_canvas = list(self.canvas.mock_calls)
            self.button.invoke()
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(self.result_text, paused_text)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Resume", "normal"))
            self.assertEqual(self.speed_box.get(), "Fast")
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(self.error_text, "Maze is too large. Maximum: 2500 cells.")

            self.entries["Rows"].value = "1"
            self.entries["Columns"].value = "1"
            self.button.invoke()
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 2)
            self.assertEqual(self.result_text, "")
            self.assertEqual((self.pause_button.text, self.pause_button.state),
                             ("Pause", "disabled"))
            self.assertEqual(self.speed_box.get(), "Fast")
            self.assertEqual(self.algorithm_box.get(), "A*")
            self.assertFalse(self.scheduler.pending)
            before_calls = list(self.canvas.mock_calls)
            before_events = self.event_overlay.call_count
            stale_callback()
            self.assertEqual(self.canvas.mock_calls, before_calls)
            self.assertEqual(self.event_overlay.call_count, before_events)

            self.run_button.invoke()
            self.assertFalse(self.scheduler.pending)
            self.finish_animation()
            self.assertIs(measure.call_args.args[1], second)
            self.assertIn("Path length: 0 moves", self.result_text)

        self.assertEqual(measure.call_count, 2)

    def test_close_while_paused_ignores_stale_callback(self) -> None:
        maze = Maze(1, 1)
        result = SearchResult(
            found=True, path=(maze.start,),
            statistics=SearchStatistics(1, 0, 0, 0),
            events=(SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(window, "measure_search_execution", return_value=(result, 0.1)),
        ):
            window.launch_window()
            self.run_button.invoke()
            _, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.assertFalse(self.scheduler.pending)
            self.root.protocol.call_args.args[1]()
            self.root.destroy.assert_called_once_with()
            before_canvas = list(self.canvas.mock_calls)
            stale_callback()
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.event_overlay.assert_not_called()

    def test_close_when_idle(self) -> None:
        with (
            patch.object(window, "generate_maze", return_value=Maze(1, 1)),
            patch.object(window, "draw_maze"),
        ):
            window.launch_window()
            self.assertEqual(self.pause_button.state, "disabled")
            self.root.protocol.call_args.args[1]()
            self.root.destroy.assert_called_once_with()
            self.assertFalse(self.scheduler.pending)

    def test_close_after_completion(self) -> None:
        maze = Maze(1, 1)
        result = SearchResult(
            found=True, path=(maze.start,),
            statistics=SearchStatistics(1, 0, 0, 0), events=(),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(window, "measure_search_execution", return_value=(result, 0.1)),
        ):
            window.launch_window()
            self.run_button.invoke()
            self.finish_animation()
            self.assertEqual(self.pause_button.state, "disabled")
            self.root.protocol.call_args.args[1]()
            self.root.destroy.assert_called_once_with()
            self.assertFalse(self.scheduler.pending)

    def test_step_forward_then_resume_processes_each_event_once(self) -> None:
        maze = Maze(1, 3)
        events = (
            SearchEvent(SearchEventType.DISCOVERED, maze.start),
            SearchEvent(SearchEventType.EXPANDED, maze.start),
            SearchEvent(SearchEventType.DISCOVERED, (0, 1)),
            SearchEvent(SearchEventType.EXPANDED, (0, 1)),
            SearchEvent(SearchEventType.GOAL_FOUND, maze.goal),
        )
        result = SearchResult(
            found=True, path=((0, 0), (0, 1), (0, 2)),
            statistics=SearchStatistics(3, 2, 2, 2), events=events,
        )
        before_maze = maze.to_json()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(
                window, "measure_search_execution", return_value=(result, 0.123)
            ) as measure,
        ):
            window.launch_window()
            before_configure = self.canvas.configure.call_count
            before_scroll = self.canvas.xview_moveto.call_count
            self.run_button.invoke()
            self.assertEqual(self.pause_button.state, "normal")
            self.assertEqual(self.step_button.state, "disabled")
            self.step_button.command()
            self.event_overlay.assert_not_called()
            self.scheduler.advance()
            self.scheduler.advance()
            self.assertEqual(self.event_overlay.call_count, 2)

            old_id, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.assertIn(old_id, self.scheduler.cancelled)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual((self.pause_button.text, self.step_button.state),
                             ("Resume", "normal"))
            self.assertIn("Progress: 2 / 5 events", self.result_text)
            scheduled_count = len(self.scheduler.scheduled)
            for index in (3, 4):
                self.step_button.invoke()
                self.assertEqual(self.event_overlay.call_count, index)
                self.assertEqual(
                    self.event_overlay.call_args,
                    call(self.canvas, maze, events[index - 1], cell_size=32),
                )
                self.assertIn(f"Progress: {index} / 5 events", self.result_text)
                self.assertEqual(self.pause_button.text, "Resume")
                self.assertEqual(len(self.scheduler.scheduled), scheduled_count)
                self.assertFalse(self.scheduler.pending)
            stale_callback()
            self.assertEqual(self.event_overlay.call_count, 4)
            self.path_overlay.assert_called_once_with(
                self.canvas, maze, (), cell_size=32
            )

            self.speed_box.set("Fast")
            self.pause_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.assertEqual(len(self.scheduler.pending), 1)
            self.scheduler.advance()
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=32) for event in events],
            )
            self.assertEqual(
                self.path_overlay.call_args,
                call(self.canvas, maze, result.path, cell_size=32),
            )
            self.assertIn("Execution time: 0.123000 s", self.result_text)
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")
            self.assertEqual(self.canvas.configure.call_count, before_configure)
            self.assertEqual(self.canvas.xview_moveto.call_count, before_scroll)
            self.assertEqual(maze.to_json(), before_maze)
            measure.assert_called_once()
            generate.assert_called_once()
            draw.assert_called_once()

    def test_stepping_final_event_completes_single_cell_search(self) -> None:
        maze = Maze(1, 1)
        event = SearchEvent(SearchEventType.GOAL_FOUND, maze.goal)
        result = SearchResult(
            found=True, path=(maze.start,),
            statistics=SearchStatistics(1, 0, 0, 0), events=(event,),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(window, "measure_search_execution", return_value=(result, 0.1))
            as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            _, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.assertEqual(self.step_button.state, "normal")
            self.step_button.invoke()
            self.event_overlay.assert_called_once_with(
                self.canvas, maze, event, cell_size=32
            )
            self.assertEqual(self.result_text.splitlines()[1], "Status: Path found")
            self.assertIn("Path length: 0 moves", self.result_text)
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, maze, result.path, cell_size=32))
            self.assertEqual((self.pause_button.state, self.step_button.state),
                             ("disabled", "disabled"))
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(len(self.scheduler.scheduled), 1)
            stale_callback()
            self.step_button.command()
            self.assertEqual(self.event_overlay.call_count, 1)
            measure.assert_called_once()

    def test_stepping_final_event_completes_unsuccessful_search(self) -> None:
        maze = Maze(1, 2)
        event = SearchEvent(SearchEventType.EXPANDED, maze.start)
        result = SearchResult(
            found=False, statistics=SearchStatistics(1, 1), events=(event,),
        )
        with (
            patch.object(window, "generate_maze", return_value=maze),
            patch.object(window, "draw_maze"),
            patch.object(window, "measure_search_execution", return_value=(result, 0.2))
            as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            self.pause_button.invoke()
            self.step_button.invoke()
            self.event_overlay.assert_called_once_with(
                self.canvas, maze, event, cell_size=32
            )
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertEqual(self.path_overlay.call_args_list,
                             [call(self.canvas, maze, (), cell_size=32)])
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")
            self.assertFalse(self.scheduler.pending)
            measure.assert_called_once()

    def test_integrated_generation_step_resume_and_two_searches(self) -> None:
        initial = Maze(2, 2)
        selected = generate_maze(
            5, 6, wall_probability=0.2, weighted_probability=0.5,
            max_cost=7, seed=42,
        )
        before = selected.to_json()
        records, execute = self.record_real_searches()
        with (
            patch.object(window, "generate_maze", side_effect=(initial, selected))
            as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            window.launch_window()
            draw.assert_called_once_with(self.canvas, initial, cell_size=32)
            for name, value in {
                "Rows": "5", "Columns": "6", "Wall probability": "0.2",
                "Weight probability": "0.5", "Maximum cost": "7",
                "Seed (optional)": "42",
            }.items():
                self.entries[name].value = value
            self.button.invoke()
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(
                generate.call_args,
                call(5, 6, wall_probability=0.2, weighted_probability=0.5,
                     max_cost=7, seed=42),
            )
            self.assertEqual(draw.call_args,
                             call(self.canvas, selected, cell_size=32))

            self.algorithm_box.set("BFS")
            self.run_button.invoke()
            bfs_result, bfs_elapsed = records[0][2:]
            self.assertGreater(len(bfs_result.events), 7)
            self.assertIs(records[0][1], selected)
            for _ in range(5):
                self.scheduler.advance()
            self.pause_button.invoke()
            self.assertIn(f"Progress: 5 / {len(bfs_result.events)} events",
                          self.result_text)
            scheduled_count = len(self.scheduler.scheduled)
            for _ in range(2):
                self.step_button.invoke()
            self.assertEqual(self.event_overlay.call_count, 7)
            self.assertEqual(len(self.scheduler.scheduled), scheduled_count)
            self.assertFalse(self.scheduler.pending)
            self.assertIn(f"Progress: 7 / {len(bfs_result.events)} events",
                          self.result_text)
            self.path_overlay.assert_called_once_with(
                self.canvas, selected, (), cell_size=32
            )

            self.speed_box.set("Fast")
            self.pause_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 5)
            self.assertEqual(len(self.scheduler.pending), 1)
            self.scheduler.advance()
            self.assertEqual(
                self.event_overlay.call_args,
                call(self.canvas, selected, bfs_result.events[7], cell_size=32),
            )
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, selected, event, cell_size=32)
                 for event in bfs_result.events],
            )
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, selected, bfs_result.path, cell_size=32))
            self.assertIn(f"Path length: {bfs_result.statistics.path_length} moves",
                          self.result_text)
            self.assertIn(f"Path cost: {bfs_result.statistics.path_cost}",
                          self.result_text)
            self.assertIn(f"Execution time: {bfs_elapsed:.6f} s",
                          self.result_text)
            self.assertFalse(self.scheduler.pending)

            self.event_overlay.reset_mock()
            self.algorithm_box.set("A*")
            self.run_button.invoke()
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 2)
            self.assertIs(records[1][1], selected)
            self.finish_animation()
            astar_result, astar_elapsed = records[1][2:]
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, selected, event, cell_size=32)
                 for event in astar_result.events],
            )
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, selected, astar_result.path, cell_size=32))
            self.assertTrue(self.result_text.startswith("Algorithm: A*\nStatus: Path found"))
            self.assertIn(f"Path cost: {astar_result.statistics.path_cost}",
                          self.result_text)
            self.assertIn(f"Execution time: {astar_elapsed:.6f} s",
                          self.result_text)
            self.assertEqual(selected.to_json(), before)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(measure.call_count, 2)

    def test_generated_weighted_maze_with_all_five_real_algorithms(self) -> None:
        maze = generate_maze(
            4, 5, wall_probability=0.0, weighted_probability=1.0,
            max_cost=9, seed=7,
        )
        before = maze.to_json()
        self.assertTrue(all(
            maze.get_cell((row, col)).cost > 1
            for row in range(maze.rows) for col in range(maze.cols)
            if (row, col) != maze.start
        ))
        records, execute = self.record_real_searches()
        costs = {}
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            window.launch_window()
            for name in window.ALGORITHMS:
                with self.subTest(algorithm=name):
                    self.algorithm_box.set(name)
                    self.run_button.invoke()
                    algorithm, received, result, elapsed = records[-1]
                    self.assertIsInstance(algorithm, window.ALGORITHMS[name])
                    self.assertIs(received, maze)
                    self.finish_animation()
                    self.assertTrue(result.found)
                    self.assertEqual((result.path[0], result.path[-1]),
                                     (maze.start, maze.goal))
                    for source, destination in zip(result.path, result.path[1:]):
                        self.assertIn(destination, maze.get_neighbors(source))
                    self.assertTrue(all(
                        not maze.get_cell(position).is_wall for position in result.path
                    ))
                    self.assertEqual(result.statistics.path_length,
                                     len(result.path) - 1)
                    self.assertEqual(result.statistics.path_cost,
                                     calculate_path_cost(maze, result.path))
                    self.assertIn(f"Path length: {len(result.path) - 1} moves",
                                  self.result_text)
                    self.assertIn(f"Path cost: {result.statistics.path_cost}",
                                  self.result_text)
                    self.assertIn(f"Execution time: {elapsed:.6f} s",
                                  self.result_text)
                    self.assertEqual(self.path_overlay.call_args,
                                     call(self.canvas, maze, result.path, cell_size=32))
                    self.assertEqual(maze.to_json(), before)
                    self.assertFalse(self.scheduler.pending)
                    costs[name] = result.statistics.path_cost

            self.assertEqual(records[0][2].statistics.path_length,
                             maze.rows + maze.cols - 2)
            self.assertEqual(costs["UCS"], costs["A*"])
            generate.assert_called_once()
            draw.assert_called_once()
            self.assertEqual(measure.call_count, 5)

    def test_switching_algorithms_during_paused_playback_discards_old_events(self) -> None:
        maze = Maze(3, 4)
        maze.set_cost((0, 1), 8)
        before = maze.to_json()
        records, execute = self.record_real_searches()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            self.event_overlay.side_effect = draw_search_event
            window.launch_window()
            self.algorithm_box.set("BFS")
            self.run_button.invoke()
            for _ in range(3):
                self.scheduler.advance()
            old_id, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.assertIn(old_id, self.scheduler.cancelled)
            self.assertEqual(self.step_button.state, "normal")

            self.algorithm_box.set("UCS")
            self.run_button.invoke()
            self.assertEqual(len(self.scheduler.pending), 1)
            self.assertEqual(self.event_overlay.call_count, 3)
            self.assertEqual(self.step_button.state, "disabled")
            self.assertEqual(self.result_text,
                             "Algorithm: UCS\nStatus: Animating exploration...")
            before_canvas = list(self.canvas.mock_calls)
            stale_callback()
            self.assertEqual(self.event_overlay.call_count, 3)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(len(self.scheduler.pending), 1)
            self.scheduler.advance()
            ucs_result = records[1][2]
            self.assertEqual(
                self.event_overlay.call_args,
                call(self.canvas, maze, ucs_result.events[0], cell_size=32),
            )
            self.finish_animation()
            self.assertEqual(
                self.event_overlay.call_args_list[3:],
                [call(self.canvas, maze, event, cell_size=32)
                 for event in ucs_result.events],
            )
            self.assertEqual(
                self.path_overlay.call_args_list,
                [call(self.canvas, maze, (), cell_size=32),
                 call(self.canvas, maze, (), cell_size=32),
                 call(self.canvas, maze, ucs_result.path, cell_size=32)],
            )
            self.assertTrue(self.result_text.startswith("Algorithm: UCS\nStatus: Path found"))
            self.assertIs(records[0][1], maze)
            self.assertIs(records[1][1], maze)
            self.assertEqual(maze.to_json(), before)
            self.assertFalse(self.scheduler.pending)
            generate.assert_called_once()
            draw.assert_called_once()
            self.assertEqual(measure.call_count, 2)

    def test_regeneration_after_stepping_replaces_maze_and_cancels_playback(self) -> None:
        first, second = Maze(20, 30), Maze(2, 3)
        before_first, before_second = first.to_json(), second.to_json()
        records, execute = self.record_real_searches()
        with (
            patch.object(window, "generate_maze", side_effect=(first, second))
            as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            window.launch_window()
            self.canvas.configure.assert_any_call(
                width=960, height=640, scrollregion=(0, 0, 960, 640)
            )
            self.canvas.configure.assert_any_call(width=800, height=600)
            self.algorithm_box.set("A*")
            self.speed_box.set("Slow")
            self.run_button.invoke()
            self.scheduler.advance()
            self.scheduler.advance()
            old_id, _, stale_callback = self.scheduler.scheduled[-1]
            self.pause_button.invoke()
            self.step_button.invoke()
            self.assertEqual(self.event_overlay.call_count, 3)
            self.assertIn("Progress: 3 /", self.result_text)
            self.canvas.xview_moveto(0.4)
            self.canvas.yview_moveto(0.6)

            self.entries["Rows"].value = "2"
            self.entries["Columns"].value = "3"
            self.button.invoke()
            self.assertIn(old_id, self.scheduler.cancelled)
            self.assertEqual(draw.call_count, 2)
            self.assertEqual(draw.call_args,
                             call(self.canvas, second, cell_size=32))
            self.canvas.configure.assert_any_call(
                width=96, height=64, scrollregion=(0, 0, 96, 64)
            )
            self.canvas.configure.assert_any_call(width=96, height=64)
            self.assertEqual(self.canvas.xview_moveto.call_args, call(0))
            self.assertEqual(self.canvas.yview_moveto.call_args, call(0))
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")
            self.assertEqual(self.algorithm_box.get(), "A*")
            self.assertEqual(self.speed_box.get(), "Slow")
            self.assertFalse(self.scheduler.pending)
            before_events = self.event_overlay.call_count
            before_canvas = list(self.canvas.mock_calls)
            stale_callback()
            self.assertEqual(self.event_overlay.call_count, before_events)
            self.assertEqual(self.canvas.mock_calls, before_canvas)

            self.algorithm_box.set("BFS")
            self.run_button.invoke()
            self.assertEqual(self.scheduler.scheduled[-1][1], 150)
            self.finish_animation()
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, second, records[1][2].path, cell_size=32))
            self.assertTrue(self.result_text.startswith("Algorithm: BFS\nStatus: Path found"))
            self.assertIs(records[0][1], first)
            self.assertIs(records[1][1], second)
            self.assertEqual(first.to_json(), before_first)
            self.assertEqual(second.to_json(), before_second)
            self.assertFalse(self.scheduler.pending)
            self.tk.Tk.assert_called_once()
            self.tk.Canvas.assert_called_once_with(self.canvas_frame)
            self.assertEqual(self.tk.Scrollbar.call_count, 2)
            self.root.mainloop.assert_called_once()
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(measure.call_count, 2)

    def test_failed_regeneration_preserves_paused_and_running_search(self) -> None:
        maze = Maze(4, 4)
        before = maze.to_json()
        records, execute = self.record_real_searches()

        def generate_or_reject(rows, cols, **options):
            if rows == 0:
                raise ValueError("rows must be positive")
            return maze

        with (
            patch.object(window, "generate_maze", side_effect=generate_or_reject)
            as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            window.launch_window()
            self.run_button.invoke()
            for _ in range(3):
                self.scheduler.advance()
            self.pause_button.invoke()
            paused_text = self.result_text
            self.canvas.xview_moveto(0.3)
            self.canvas.yview_moveto(0.4)
            before_canvas = list(self.canvas.mock_calls)
            before_cancel = list(self.scheduler.cancelled)

            self.entries["Rows"].value = "0"
            self.button.invoke()
            self.assertEqual(self.error_text, "Rows must be a positive integer.")
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(self.scheduler.cancelled, before_cancel)
            self.assertEqual(self.result_text, paused_text)
            self.assertEqual(self.step_button.state, "normal")

            self.entries["Rows"].value = "51"
            self.entries["Columns"].value = "50"
            self.button.invoke()
            self.assertEqual(self.error_text,
                             "Maze is too large. Maximum: 2500 cells.")
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertEqual(self.scheduler.cancelled, before_cancel)
            self.assertEqual(self.step_button.state, "normal")
            self.assertEqual(maze.to_json(), before)

            self.step_button.invoke()
            self.assertIn("Progress: 4 /", self.result_text)
            self.pause_button.invoke()
            pending = dict(self.scheduler.pending)
            self.assertEqual(len(pending), 1)
            self.button.invoke()
            self.assertEqual(self.scheduler.pending, pending)
            self.assertEqual(self.scheduler.cancelled, before_cancel)
            self.assertEqual(generate.call_count, 2)
            self.finish_animation()
            result = records[0][2]
            self.assertEqual(
                self.event_overlay.call_args_list,
                [call(self.canvas, maze, event, cell_size=32)
                 for event in result.events],
            )
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, maze, result.path, cell_size=32))
            self.assertEqual(self.canvas.xview_moveto.call_args, call(0.3))
            self.assertEqual(self.canvas.yview_moveto.call_args, call(0.4))
            self.assertEqual(maze.to_json(), before)
            self.assertFalse(self.scheduler.pending)
            measure.assert_called_once()

    def test_weighted_search_uses_real_renderer_without_hiding_cell_data(self) -> None:
        maze = Maze(3, 4)
        maze.set_endpoints((0, 1), (2, 2))
        maze.set_wall((1, 1))
        maze.set_cost(maze.start, 9)
        maze.set_cost((0, 2), 6)
        maze.set_cost((2, 1), 3)
        maze.set_cost(maze.goal, 5)
        before = maze.to_json()
        records, execute = self.record_real_searches()
        with (
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            self.event_overlay.side_effect = draw_search_event
            self.path_overlay.side_effect = draw_solution_path
            window.launch_window()
            base_rectangles = self.canvas.create_rectangle.call_args_list
            self.assertIn(
                call(32, 32, 64, 64, fill=WALL_COLOR, outline=GRID_COLOR),
                base_rectangles,
            )
            self.assertTrue(any(
                item.args == (64, 0, 96, 32)
                and item.kwargs["fill"] == WEIGHTED_COLOR
                for item in base_rectangles
            ))
            labels = {
                (item.args[0], item.args[1]): item.kwargs["text"]
                for item in self.canvas.create_text.call_args_list
            }
            self.assertEqual(labels[(48.0, 16.0)], "S\n9")
            self.assertEqual(labels[(80.0, 16.0)], "6")
            self.assertEqual(labels[(80.0, 80.0)], "G\n5")
            original_text_calls = list(self.canvas.create_text.call_args_list)

            self.algorithm_box.set("UCS")
            self.run_button.invoke()
            algorithm, received, result, elapsed = records[0]
            self.assertIsInstance(algorithm, window.UniformCostSearch)
            self.assertIs(received, maze)
            self.scheduler.advance()
            self.assertEqual(result.events[0],
                             SearchEvent(SearchEventType.DISCOVERED, maze.start))
            self.assertEqual(self.canvas.create_rectangle.call_args,
                             call(35, 3, 61, 29, fill="", outline=DISCOVERED_COLOR,
                                  width=3, tags=(SEARCH_TAG, "search-cell-0-1")))
            self.finish_animation()
            self.assertTrue(result.found)
            self.assertEqual(result.statistics.path_cost, 11)
            self.assertEqual(calculate_path_cost(maze, result.path), 11)
            self.assertIn("Path cost: 11", self.result_text)
            self.assertIn(f"Execution time: {elapsed:.6f} s", self.result_text)
            self.assertTrue(all(
                not maze.get_cell(position).is_wall for position in result.path
            ))
            path_rectangles = [
                item for item in self.canvas.create_rectangle.call_args_list
                if item.kwargs.get("tags") == PATH_TAG
            ]
            self.assertEqual(len(path_rectangles), len(result.path))
            for item, (row, col) in zip(path_rectangles, result.path):
                self.assertEqual(item.args,
                                 (col * 32 + 3, row * 32 + 3,
                                  (col + 1) * 32 - 3, (row + 1) * 32 - 3))
                self.assertEqual(item.kwargs["outline"], PATH_COLOR)
                self.assertEqual(item.kwargs["fill"], "")
            self.canvas.delete.assert_any_call(SEARCH_TAG)
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 1)
            self.assertEqual(self.canvas.create_text.call_args_list,
                             original_text_calls)
            self.assertEqual(maze.to_json(), before)
            self.assertFalse(self.scheduler.pending)
            generate.assert_called_once()
            draw.assert_called_once()
            measure.assert_called_once()

    def test_single_cell_unreachable_and_empty_event_workflows(self) -> None:
        single = Maze(1, 1)
        blocked = Maze(2, 2)
        blocked.set_wall((0, 1))
        blocked.set_wall((1, 0))
        before_single, before_blocked = single.to_json(), blocked.to_json()
        records, execute = self.record_real_searches()

        def execute_or_return_empty(algorithm, maze):
            if len(records) == 2:
                result = SearchResult(
                    found=False, statistics=SearchStatistics(0, 0), events=(),
                )
                records.append((algorithm, maze, result, 0.25))
                return result, 0.25
            return execute(algorithm, maze)

        with (
            patch.object(window, "generate_maze", side_effect=(single, blocked))
            as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution",
                         side_effect=execute_or_return_empty) as measure,
        ):
            window.launch_window()
            self.assertNotIn("Replay", [button.text for button in self.buttons])
            self.assertEqual(self.step_button.state, "disabled")
            self.run_button.invoke()
            self.finish_animation()
            self.assertEqual(records[0][2].path, (single.start,))
            self.assertIn("Path length: 0 moves", self.result_text)
            self.assertIn("Path cost: 0", self.result_text)
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, single, (single.start,), cell_size=32))
            self.assertFalse(self.scheduler.pending)

            self.entries["Rows"].value = "2"
            self.entries["Columns"].value = "2"
            self.button.invoke()
            self.run_button.invoke()
            self.finish_animation()
            self.assertFalse(records[1][2].found)
            self.assertEqual(records[1][2].path, ())
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Path length: N/A", self.result_text)
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, blocked, (), cell_size=32))
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")

            scheduled_count = len(self.scheduler.scheduled)
            self.run_button.invoke()
            self.assertEqual(len(self.scheduler.scheduled), scheduled_count)
            self.assertFalse(self.scheduler.pending)
            self.assertIn("Status: No path found", self.result_text)
            self.assertIn("Execution time: 0.250000 s", self.result_text)
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")
            self.assertEqual(single.to_json(), before_single)
            self.assertEqual(blocked.to_json(), before_blocked)

            stale_callback = self.scheduler.scheduled[-1][2]
            self.root.protocol.call_args.args[1]()
            self.root.destroy.assert_called_once()
            before_canvas = list(self.canvas.mock_calls)
            stale_callback()
            self.assertEqual(self.canvas.mock_calls, before_canvas)
            self.assertFalse(self.scheduler.pending)
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 2)
            self.assertEqual(measure.call_count, 3)

    def test_scroll_viewport_is_unchanged_through_search_controls(self) -> None:
        large, small = Maze(20, 30), Maze(2, 3)
        before = large.to_json()
        records, execute = self.record_real_searches()
        with (
            patch.object(window, "generate_maze", side_effect=(large, small))
            as generate,
            patch.object(window, "draw_maze", wraps=draw_maze) as draw,
            patch.object(window, "measure_search_execution", side_effect=execute)
            as measure,
        ):
            window.launch_window()
            self.canvas.configure.assert_any_call(
                width=960, height=640, scrollregion=(0, 0, 960, 640)
            )
            self.canvas.configure.assert_any_call(width=800, height=600)
            self.canvas.xview_moveto(0.35)
            self.canvas.yview_moveto(0.45)
            x_calls = self.canvas.xview_moveto.call_count
            y_calls = self.canvas.yview_moveto.call_count
            configuration_count = self.canvas.configure.call_count
            self.run_button.invoke()
            for _ in range(5):
                self.scheduler.advance()
            self.pause_button.invoke()
            self.step_button.invoke()
            self.step_button.invoke()
            self.pause_button.invoke()
            self.finish_animation()
            self.assertEqual(self.canvas.xview_moveto.call_count, x_calls)
            self.assertEqual(self.canvas.yview_moveto.call_count, y_calls)
            self.assertEqual(self.canvas.configure.call_count, configuration_count)
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 1)
            self.assertEqual(self.canvas.xview_moveto.call_args, call(0.35))
            self.assertEqual(self.canvas.yview_moveto.call_args, call(0.45))
            self.assertEqual(self.path_overlay.call_args,
                             call(self.canvas, large, records[0][2].path, cell_size=32))
            self.assertEqual(large.to_json(), before)
            self.assertFalse(self.scheduler.pending)

            self.entries["Rows"].value = "2"
            self.entries["Columns"].value = "3"
            self.button.invoke()
            self.canvas.configure.assert_any_call(
                width=96, height=64, scrollregion=(0, 0, 96, 64)
            )
            self.canvas.configure.assert_any_call(width=96, height=64)
            self.assertEqual(self.canvas.xview_moveto.call_args, call(0))
            self.assertEqual(self.canvas.yview_moveto.call_args, call(0))
            self.assertEqual(self.canvas.delete.call_args_list.count(call("all")), 2)
            self.assertEqual(self.result_text, "")
            self.assertEqual(self.pause_button.state, "disabled")
            self.assertEqual(self.step_button.state, "disabled")
            self.assertEqual(generate.call_count, 2)
            self.assertEqual(draw.call_count, 2)
            measure.assert_called_once()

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
