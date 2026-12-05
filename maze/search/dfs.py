"""Iterative depth-first search through a maze."""

from collections.abc import Iterator

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints


class DepthFirstSearch:
    """Explore the first available branch before trying its siblings."""

    def search(self, maze: Maze) -> SearchResult:
        """Return a path, exploration statistics, and events in traversal order."""
        validate_search_endpoints(maze)

        discovered = {maze.start}
        parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
        events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
        nodes_expanded = 0
        stack: list[tuple[Coordinate, Iterator[Coordinate] | None]] = [
            (maze.start, None)
        ]

        while stack:
            current, neighbors = stack[-1]
            if neighbors is None:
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
                stack[-1] = (current, iter(maze.get_neighbors(current)))
                continue

            try:
                neighbor = next(neighbors)
            except StopIteration:
                stack.pop()
                continue

            if neighbor in discovered:
                continue
            discovered.add(neighbor)
            parents[neighbor] = current
            events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))
            stack.append((neighbor, None))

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
