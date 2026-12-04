"""Measure maze search execution time."""

import time

from maze.maze import Maze
from maze.search.interface import SearchAlgorithm
from maze.search.result import SearchResult


def measure_search_execution(
    algorithm: SearchAlgorithm,
    maze: Maze,
) -> tuple[SearchResult, float]:
    """Run one search and return its result with elapsed seconds."""
    start = time.perf_counter()
    result = algorithm.search(maze)
    elapsed = time.perf_counter() - start
    return result, elapsed
