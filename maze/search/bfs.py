"""Breadth-first search for a shortest-move path through a maze."""

from collections import deque

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints


class BreadthFirstSearch:
    """Explore walkable cells in FIFO order, independent of movement cost."""

    def search(self, maze: Maze) -> SearchResult:
        """Return a shortest-move path and the events emitted during exploration.

        A goal is discovered when queued, then reported as found when dequeued;
        it is never expanded.
        """
        validate_search_endpoints(maze)

        frontier = deque([maze.start])
        discovered = {maze.start}
        parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
        events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
        nodes_expanded = 0

        while frontier:
            current = frontier.popleft()
            if current == maze.goal:
                events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
                path = reconstruct_path(parents, maze.start, maze.goal)
                if not path:
                    raise RuntimeError("goal reached without a parent path")
                path_cost = calculate_path_cost(maze, path)
                statistics = SearchStatistics(
                    nodes_discovered=len(discovered),
                    nodes_expanded=nodes_expanded,
                    path_length=len(path) - 1,
                    path_cost=path_cost,
                )
                return SearchResult(
                    found=True,
                    path=path,
                    statistics=statistics,
                    events=tuple(events),
                )

            events.append(SearchEvent(SearchEventType.EXPANDED, current))
            nodes_expanded += 1
            for neighbor in maze.get_neighbors(current):
                if neighbor in discovered:
                    continue
                discovered.add(neighbor)
                parents[neighbor] = current
                frontier.append(neighbor)
                events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))

        statistics = SearchStatistics(
            nodes_discovered=len(discovered),
            nodes_expanded=nodes_expanded,
            path_length=None,
            path_cost=None,
        )
        return SearchResult(
            found=False,
            statistics=statistics,
            events=tuple(events),
        )
