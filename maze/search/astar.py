"""A* Search for minimum-cost maze paths."""

from maze.maze import Maze
from maze.search.best_first import _best_first_search
from maze.search.result import SearchResult


class AStarSearch:
    """Find minimum-cost paths using accumulated cost and Manhattan distance."""

    def search(self, maze: Maze) -> SearchResult:
        return _best_first_search(
            maze,
            priority=lambda g, h: g + h,
            relax=True,
        )
