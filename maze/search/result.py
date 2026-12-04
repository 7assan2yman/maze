"""Final outcomes of maze search algorithms."""

from dataclasses import dataclass

from maze.coordinates import Coordinate
from maze.search.events import SearchEvent
from maze.search.statistics import SearchStatistics


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Final search outcome, with optional measurements and ordered events."""

    found: bool
    path: tuple[Coordinate, ...] = ()
    statistics: SearchStatistics | None = None
    events: tuple[SearchEvent, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.found, bool):
            raise TypeError("found must be a boolean")
        if not isinstance(self.path, tuple):
            raise TypeError("path must be a tuple")

        for coordinate in self.path:
            if not isinstance(coordinate, tuple) or len(coordinate) != 2:
                raise TypeError("path coordinates must be tuples of two integers")
            if any(
                isinstance(index, bool) or not isinstance(index, int)
                for index in coordinate
            ):
                raise TypeError("path coordinates must be tuples of two integers")

        if self.found and not self.path:
            raise ValueError("a found path must be nonempty")
        if not self.found and self.path:
            raise ValueError("an unsuccessful search must have an empty path")

        if self.statistics is not None:
            if not isinstance(self.statistics, SearchStatistics):
                raise TypeError("statistics must be a SearchStatistics instance")
            if self.found:
                if (
                    self.statistics.path_length != len(self.path) - 1
                    or self.statistics.path_cost is None
                ):
                    raise ValueError("statistics must describe the found path")
            elif (
                self.statistics.path_length is not None
                or self.statistics.path_cost is not None
            ):
                raise ValueError("an unsuccessful search cannot have path metrics")

        if not isinstance(self.events, tuple):
            raise TypeError("events must be a tuple")
        if any(not isinstance(event, SearchEvent) for event in self.events):
            raise TypeError("events must contain SearchEvent objects")
