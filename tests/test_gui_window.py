"""Headless tests for the basic Tkinter maze window."""

import importlib
import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

import maze.app as app
import maze.gui.window as window
from maze.maze import Maze


class TestLaunchWindow(unittest.TestCase):
    def test_creates_one_window_and_draws_the_generated_maze(self) -> None:
        maze = Maze(2, 3)
        before = maze.to_json()
        root = Mock()
        canvas = Mock()
        tkinter = ModuleType("tkinter")
        tkinter.Tk = Mock(return_value=root)
        tkinter.Canvas = Mock(return_value=canvas)

        with (
            patch.dict(sys.modules, {"tkinter": tkinter}),
            patch.object(window, "generate_maze", return_value=maze) as generate,
            patch.object(window, "draw_maze") as draw,
        ):
            self.assertIsNone(window.launch_window())

        generate.assert_called_once_with(
            15,
            20,
            wall_probability=0.3,
            weighted_probability=0.25,
            max_cost=9,
        )
        tkinter.Tk.assert_called_once_with()
        root.title.assert_called_once_with("Maze Pathfinding")
        tkinter.Canvas.assert_called_once_with(root)
        canvas.pack.assert_called_once_with(padx=12, pady=12)
        draw.assert_called_once_with(canvas, maze)
        self.assertIs(draw.call_args.args[1], maze)
        root.mainloop.assert_called_once_with()
        self.assertEqual(maze.to_json(), before)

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


if __name__ == "__main__":
    unittest.main()
