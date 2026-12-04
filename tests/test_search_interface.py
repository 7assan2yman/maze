import unittest
from typing import get_type_hints

from maze.maze import Maze
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult


class FailureDummy:
    def __init__(self) -> None:
        self.received_maze: Maze | None = None

    def search(self, maze: Maze) -> SearchResult:
        self.received_maze = maze
        return SearchResult(found=False)


class SuccessDummy:
    def search(self, maze: Maze) -> SearchResult:
        return SearchResult(found=True, path=(maze.start,))


class TestSearchAlgorithm(unittest.TestCase):
    @staticmethod
    def execute(algorithm: SearchAlgorithm, maze: Maze) -> SearchResult:
        return algorithm.search(maze)

    def test_protocol_declares_maze_input_and_result_output(self) -> None:
        self.assertEqual(
            get_type_hints(SearchAlgorithm.search),
            {"maze": Maze, "return": SearchResult},
        )

    def test_structural_implementation_receives_maze_and_returns_failure(self) -> None:
        maze = Maze(2, 2)
        before = (maze.snapshot(), maze.start, maze.goal)
        dummy = FailureDummy()
        algorithm: SearchAlgorithm = dummy

        result = algorithm.search(maze)

        self.assertNotIn(SearchAlgorithm, FailureDummy.__mro__)
        self.assertIs(dummy.received_maze, maze)
        self.assertIsInstance(result, SearchResult)
        self.assertEqual(result, SearchResult(found=False))
        self.assertEqual((maze.snapshot(), maze.start, maze.goal), before)

    def test_successful_result_can_be_returned_for_single_cell_maze(self) -> None:
        maze = Maze(1, 1)
        algorithm: SearchAlgorithm = SuccessDummy()

        result = algorithm.search(maze)

        self.assertIsInstance(result, SearchResult)
        self.assertEqual(result, SearchResult(found=True, path=(maze.start,)))
        self.assertEqual(maze.start, maze.goal)

    def test_different_implementations_use_the_same_calling_convention(self) -> None:
        maze = Maze(1, 1)
        cases: tuple[tuple[SearchAlgorithm, SearchResult], ...] = (
            (FailureDummy(), SearchResult(found=False)),
            (SuccessDummy(), SearchResult(found=True, path=((0, 0),))),
        )

        for algorithm, expected in cases:
            with self.subTest(algorithm=type(algorithm).__name__):
                self.assertEqual(self.execute(algorithm, maze), expected)
