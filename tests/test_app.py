import io
import unittest
from contextlib import redirect_stdout

from maze.app import main


class TestApp(unittest.TestCase):
    def test_main_prints_initialization_message(self) -> None:
        output = io.StringIO()

        with redirect_stdout(output):
            main()

        self.assertEqual(output.getvalue(), "Maze AI project initialized.\n")
