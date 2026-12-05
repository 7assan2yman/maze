"""Shared heap-based best-first maze search."""

import heapq
from collections.abc import Callable
from itertools import count

from maze.coordinates import Coordinate
from maze.maze import Maze
from maze.search.cost import calculate_path_cost
from maze.search.events import SearchEvent, SearchEventType
from maze.search.path import reconstruct_path
from maze.search.result import SearchResult
from maze.search.statistics import SearchStatistics
from maze.search.validation import validate_search_endpoints


def _manhattan_distance(position: Coordinate, goal: Coordinate) -> int:
    """Return the number of grid steps between two coordinates."""
    return abs(position[0] - goal[0]) + abs(position[1] - goal[1])


def _best_first_search(
    maze: Maze,
    *,
    priority: Callable[[int, int], int],
    relax: bool,
) -> SearchResult:
    """Search with a priority over accumulated cost and Manhattan distance.

    Settled nodes stay closed. With relaxation, this assumes positive movement
    costs and a consistent heuristic, as in the intended g + Manhattan policy.
    """
    validate_search_endpoints(maze)

    sequence = count()
    frontier: list[tuple[int, int, int, Coordinate]] = []
    start_h = _manhattan_distance(maze.start, maze.goal)
    heapq.heappush(frontier, (priority(0, start_h), next(sequence), 0, maze.start))
    best_cost: dict[Coordinate, int] = {maze.start: 0}
    parents: dict[Coordinate, Coordinate | None] = {maze.start: None}
    settled: set[Coordinate] = set()
    events = [SearchEvent(SearchEventType.DISCOVERED, maze.start)]
    nodes_expanded = 0

    while frontier:
        _, _, current_g, current = heapq.heappop(frontier)
        if current_g != best_cost[current] or current in settled:
            continue

        settled.add(current)
        if current == maze.goal:
            events.append(SearchEvent(SearchEventType.GOAL_FOUND, current))
            path = reconstruct_path(parents, maze.start, maze.goal)
            if not path:
                raise RuntimeError("goal reached without a parent path")
            path_cost = calculate_path_cost(maze, path)
            if path_cost != current_g:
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
            candidate_g = current_g + maze.get_movement_cost(current, neighbor)
            previous_g = best_cost.get(neighbor)
            if previous_g is not None and (
                not relax or candidate_g >= previous_g
            ):
                continue

            best_cost[neighbor] = candidate_g
            parents[neighbor] = current
            neighbor_h = _manhattan_distance(neighbor, maze.goal)
            heapq.heappush(
                frontier,
                (
                    priority(candidate_g, neighbor_h),
                    next(sequence),
                    candidate_g,
                    neighbor,
                ),
            )
            if previous_g is None:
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
