"""Shared calling convention for maze search algorithms."""

from typing import Protocol

from maze.maze import Maze
from maze.search.result import SearchResult


class SearchAlgorithm(Protocol):
    """Search a maze from its start to its goal."""

    def search(self, maze: Maze) -> SearchResult:
        ...
