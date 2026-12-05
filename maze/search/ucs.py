"""Uniform-cost search through a maze."""

import heapq
from itertools import count

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints


class UniformCostSearch:
    """Find paths with minimum accumulated movement cost."""

    def search(self, maze: Maze) -> SearchResult:
        """Expand the cheapest unsettled coordinate and record its search events."""
        validate_search_endpoints(maze)

        sequence = count()
        frontier: list[tuple[int, int, Coordinate]] = []
        heapq.heappush(frontier, (0, next(sequence), maze.start))
        best_cost: dict[Coordinate, int] = {maze.start: 0}
        parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
        settled: set[Coordinate] = set()
        events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
        nodes_expanded = 0

        while frontier:
            current_cost, _, current = heapq.heappop(frontier)
            if current_cost != best_cost[current] or current in settled:
                continue

            settled.add(current)
            if current == maze.goal:
                events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
                path = reconstruct_path(parents, maze.start, maze.goal)
                if not path:
                    raise RuntimeError("goal reached without a parent path")
                path_cost = calculate_path_cost(maze, path)
                if path_cost != current_cost:
                    raise RuntimeError("reconstructed path cost differs from best cost")
                statistics = SearchStatistics(
                    nodes_discovered=len(best_cost),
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
                if neighbor in settled:
                    continue
                new_cost = current_cost + maze.get_movement_cost(current, neighbor)
                previous_cost = best_cost.get(neighbor)
                if previous_cost is not None and new_cost >= previous_cost:
                    continue

                best_cost[neighbor] = new_cost
                parents[neighbor] = current
                heapq.heappush(frontier, (new_cost, next(sequence), neighbor))
                if previous_cost is None:
                    events.append(SearchEvent(SearchEventType.DISCOVERED, neighbor))

        statistics = SearchStatistics(
            nodes_discovered=len(best_cost),
            nodes_expanded=nodes_expanded,
            path_length=None,
            path_cost=None,
        )
        return SearchResult(
            found=False,
            statistics=statistics,
            events=tuple(events),
        )
