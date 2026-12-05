import unittest
from unittest.mock import patch

from maze.app import main


class TestApp(unittest.TestCase):
    def test_main_launches_window_once(self) -> None:
        with patch("maze.gui.window.launch_window") as launch_window:
            self.assertIsNone(main())

        launch_window.assert_called_once_with()
