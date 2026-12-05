"""Greedy Best-First Search for maze paths."""

from maze.maze import Maze
from maze.search.best_first import _best_first_search
from maze.search.result import SearchResult


class GreedyBestFirstSearch:
    """Search using Manhattan distance as the sole priority."""

    def search(self, maze: Maze) -> SearchResult:
        return _best_first_search(
            maze,
            priority=lambda g, h: h,
            relax=False,
        )
